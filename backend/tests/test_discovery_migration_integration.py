"""Migração da ingestão de ofertas em bancos novos (spec 0086): vazio, com dados e reversão."""

import uuid

import psycopg
import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url

from alembic import command
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    database_url_for_tests,
    rows,
    seed_personal_data,
    snapshot,
)

PREVIOUS = "20261203workerheartbeat"
HEAD_PRIVATE = (
    "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND c.relname = ANY(:tables) AND c.relrowsecurity"
)


@pytest.fixture
def fresh_database(monkeypatch):
    """Um banco novo e vazio, só para este teste, no mesmo servidor de TEST_DATABASE_URL."""
    base = make_url(database_url_for_tests())
    name = f"bp_migration_test_{uuid.uuid4().hex[:12]}"
    admin = base.set(database="postgres").render_as_string(hide_password=False).replace("+psycopg", "")
    try:
        with psycopg.connect(admin, autocommit=True) as connection:
            connection.execute(f'CREATE DATABASE "{name}"')
    except psycopg.errors.InsufficientPrivilege:
        pytest.skip("O usuário de teste não pode criar bancos temporários")
    url = base.set(database=name).render_as_string(hide_password=False)
    monkeypatch.setenv("DATABASE_URL", url)
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    yield engine
    engine.dispose()
    with psycopg.connect(admin, autocommit=True) as connection:
        connection.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_upgrade_on_an_empty_database_creates_private_typed_tables_and_downgrade_removes_them(fresh_database):
    engine = fresh_database
    command.upgrade(Config("alembic.ini"), "head")
    assert set(DISCOVERY_TABLES) <= tables(engine)
    private = {row[0] for row in rows(engine, HEAD_PRIVATE, tables=list(DISCOVERY_TABLES))}
    assert private == set(DISCOVERY_TABLES)
    assert rows(engine, "SELECT 1 FROM pg_policies WHERE tablename LIKE 'discovery_%'") == []

    scales = dict(rows(
        engine,
        "SELECT table_name || '.' || column_name, numeric_precision::text || ',' || numeric_scale::text "
        "FROM information_schema.columns WHERE table_name LIKE 'discovery_%' AND data_type = 'numeric'",
    ))
    assert scales == {
        "discovery_offers.price": "12,2", "discovery_offers.reference_price": "12,2",
        "discovery_price_observations.price": "12,2",
    }
    instants = rows(
        engine,
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_name LIKE 'discovery_%' "
        "AND (column_name LIKE '%\\_at' OR column_name = 'attempted_at')",
    )
    assert instants and {data_type for _, data_type in instants} == {"timestamp with time zone"}

    command.downgrade(Config("alembic.ini"), PREVIOUS)
    assert not set(DISCOVERY_TABLES) & tables(engine)
    assert set(PERSONAL_TABLES) <= tables(engine)
    command.upgrade(Config("alembic.ini"), "head")
    assert set(DISCOVERY_TABLES) <= tables(engine)


def test_upgrade_and_downgrade_with_existing_data_leave_it_untouched(fresh_database):
    engine = fresh_database
    command.upgrade(Config("alembic.ini"), PREVIOUS)
    seed_personal_data(engine)
    before = snapshot(engine, PERSONAL_TABLES)
    assert before["users"][0] == 1 and before["price_alerts"][0] == 1

    command.upgrade(Config("alembic.ini"), "head")
    assert snapshot(engine, PERSONAL_TABLES) == before

    command.downgrade(Config("alembic.ini"), PREVIOUS)
    assert snapshot(engine, PERSONAL_TABLES) == before
    assert not set(DISCOVERY_TABLES) & tables(engine)


def test_no_discovery_table_references_the_personal_domain(fresh_database):
    engine = fresh_database
    command.upgrade(Config("alembic.ini"), "head")
    references = rows(
        engine,
        "SELECT DISTINCT tc.table_name, ccu.table_name FROM information_schema.table_constraints tc "
        "JOIN information_schema.constraint_column_usage ccu ON ccu.constraint_name = tc.constraint_name "
        "WHERE tc.constraint_type = 'FOREIGN KEY' AND tc.table_name LIKE 'discovery_%'",
    )
    assert references and all(target.startswith("discovery_") for _, target in references)
