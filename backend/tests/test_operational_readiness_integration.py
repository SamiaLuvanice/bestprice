"""Spec 0067: prontidão e heartbeat contra PostgreSQL real migrado (AC02–AC06), revista pela 0101."""

import os

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.monitoring import worker
from app.operations.readiness import code_migration_head, evaluate_readiness

PREVIOUS_REVISION = "20261202pricextremes"


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch):
    test_url = os.environ.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.skip("TEST_DATABASE_URL não configurada para integração PostgreSQL")
    monkeypatch.setenv("DATABASE_URL", test_url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(test_url.replace("postgresql://", "postgresql+psycopg://", 1))
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM worker_heartbeats"))
    yield engine
    command.upgrade(Config("alembic.ini"), "head")  # o banco de teste sempre volta ao head
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM worker_heartbeats"))
    engine.dispose()


def test_migration_creates_heartbeat_table_with_rls_and_downgrade_drops_it(engine) -> None:
    assert "worker_heartbeats" in inspect(engine).get_table_names()
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT relrowsecurity FROM pg_class WHERE relname = 'worker_heartbeats'"))
    command.downgrade(Config("alembic.ini"), PREVIOUS_REVISION)
    assert "worker_heartbeats" not in inspect(engine).get_table_names()


def test_worker_still_records_its_cycle_and_readiness_does_not_need_it(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    def not_configured():
        raise worker.ApiError(503, "integration_not_configured", "Integração indisponível no momento.")

    head = code_migration_head()
    healthy = {"database": {"status": "ok"}, "migrations": {"status": "ok", "applied": head, "expected": head}}
    before = evaluate_readiness(engine)
    assert (before["status"], before["signals"]) == ("ok", healthy)

    monkeypatch.setattr(worker, "build_marketplace_client", not_configured)
    assert worker.run_once(engine) == "waiting_integration"
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT status FROM worker_heartbeats")) == "waiting_integration"
    assert evaluate_readiness(engine)["signals"] == healthy


def test_models_match_the_migrated_schema(engine) -> None:
    """Spec 0101, AC01: mover modelos entre módulos não gera migração."""
    command.check(Config("alembic.ini"))


def test_migration_behind_head_is_reported_on_real_postgres(engine) -> None:
    command.downgrade(Config("alembic.ini"), PREVIOUS_REVISION)

    report = evaluate_readiness(engine)

    assert report["status"] == "alert"
    assert report["signals"]["database"] == {"status": "ok"}
    assert report["signals"]["migrations"] == {
        "status": "failed", "applied": PREVIOUS_REVISION, "expected": code_migration_head(),
    }
