"""Migração dos favoritos de ofertas (spec 0091): tabela privada, tipos e reversão."""

import subprocess
import sys

from alembic.config import Config

from alembic import command
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    rows,
    seed_personal_data,
    snapshot,
)
from tests.test_discovery_migration_integration import fresh_database, tables

__all__ = ["fresh_database"]

PREVIOUS = "20261223discoveryexec"
OTHERS = (*DISCOVERY_TABLES, *PERSONAL_TABLES)


def test_upgrade_creates_a_private_table_tied_only_to_the_account(fresh_database):
    engine = fresh_database
    command.upgrade(Config("alembic.ini"), "head")
    columns = rows(
        engine,
        "SELECT column_name, data_type, is_nullable FROM information_schema.columns "
        "WHERE table_name = 'offer_favorites' ORDER BY ordinal_position",
    )
    # Só a ligação e o momento: nenhuma cópia de título, preço ou imagem.
    assert columns == [
        ("user_id", "uuid", "NO"), ("offer_id", "uuid", "NO"), ("saved_at", "timestamp with time zone", "NO"),
    ]
    constraints = {row[0] for row in rows(
        engine,
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conrelid = 'offer_favorites'::regclass AND contype <> 'n'",
    )}
    assert constraints == {"PRIMARY KEY (user_id, offer_id)", "FOREIGN KEY (user_id) REFERENCES users(id)"}
    assert rows(engine, "SELECT relrowsecurity FROM pg_class WHERE relname = 'offer_favorites'") == [(True,)]
    assert rows(engine, "SELECT 1 FROM pg_policies WHERE tablename = 'offer_favorites'") == []


def test_upgrade_and_downgrade_leave_existing_data_untouched(fresh_database):
    engine = fresh_database
    command.upgrade(Config("alembic.ini"), PREVIOUS)
    seed_personal_data(engine)
    before = snapshot(engine, OTHERS)
    command.upgrade(Config("alembic.ini"), "head")
    assert "offer_favorites" in tables(engine) and snapshot(engine, OTHERS) == before
    command.downgrade(Config("alembic.ini"), PREVIOUS)
    assert "offer_favorites" not in tables(engine) and snapshot(engine, OTHERS) == before


def test_alembic_sees_every_mapped_table(fresh_database):
    """Modelo fora de `alembic/env.py` faria a próxima revisão automática propor apagar a tabela dele.

    Roda em outro processo: neste, os testes já importaram todos os modelos.
    """
    command.upgrade(Config("alembic.ini"), "head")
    result = subprocess.run([sys.executable, "-m", "alembic", "check"], capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
