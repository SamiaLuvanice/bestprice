"""Spec 0067: prontidão e heartbeat contra PostgreSQL real migrado (AC02–AC06)."""

import os
from datetime import UTC, datetime

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command
from app.monitoring import worker
from app.operations.readiness import (
    ReadinessSettings,
    code_migration_head,
    evaluate_readiness,
)

PREVIOUS_REVISION = "20261202pricextremes"
SETTINGS = ReadinessSettings(worker_max_age_seconds=900, max_check_delay_seconds=7200, max_consecutive_failures=3)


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


def test_worker_heartbeat_makes_readiness_healthy_on_real_postgres(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    def not_configured():
        raise worker.ApiError(503, "integration_not_configured", "Integração indisponível no momento.")

    monkeypatch.setattr(worker, "build_marketplace_client", not_configured)
    before = evaluate_readiness(engine, SETTINGS)
    assert before["signals"]["worker"]["status"] == "failed"

    assert worker.run_once(engine) == "waiting_integration"
    report = evaluate_readiness(engine, SETTINGS)

    assert report["signals"]["database"] == {"status": "ok"}
    assert report["signals"]["migrations"]["status"] == "ok"
    assert report["signals"]["migrations"]["applied"] == code_migration_head()
    assert report["signals"]["worker"]["status"] == "ok"
    assert report["signals"]["worker"]["last_status"] == "waiting_integration"
    finished = datetime.fromisoformat(report["signals"]["worker"]["last_cycle_finished_at"])
    assert finished.tzinfo is not None and finished <= datetime.now(UTC)


def test_migration_behind_head_is_reported_on_real_postgres(engine) -> None:
    command.downgrade(Config("alembic.ini"), PREVIOUS_REVISION)

    report = evaluate_readiness(engine, SETTINGS)

    assert report["status"] == "alert"
    assert report["signals"]["database"] == {"status": "ok"}
    assert report["signals"]["migrations"] == {
        "status": "failed", "applied": PREVIOUS_REVISION, "expected": code_migration_head(),
    }
    # A tabela do heartbeat ainda não existe: só o sinal do worker falha, os demais continuam lidos.
    assert report["signals"]["worker"] == {"status": "failed", "error": "ProgrammingError"}
    assert report["signals"]["integration"]["status"] == "ok"
