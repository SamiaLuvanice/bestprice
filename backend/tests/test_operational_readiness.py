"""Spec 0067 — sinais de prontidão operacional (AC01–AC05, AC07–AC09)."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.security import hash_password
from app.db import Base
from app.monitoring.models import WorkerHeartbeat
from app.operations import readiness
from app.operations.readiness import (
    ReadinessSettings,
    evaluate_readiness,
    load_readiness_settings,
)
from app.products.models import Product, TrackedProduct, User

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
HEAD = "20261203workerheartbeat"
SETTINGS = ReadinessSettings(worker_max_age_seconds=900, max_check_delay_seconds=7200, max_consecutive_failures=3)


@pytest.fixture
def engine():
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
        connection.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": HEAD})
    return engine


def _beat(engine, *, age: timedelta = timedelta(minutes=1), status: str = "ok") -> None:
    with Session(engine) as session:
        session.merge(WorkerHeartbeat(
            name="monitoring", cycle_started_at=NOW - age - timedelta(seconds=5),
            cycle_finished_at=NOW - age, status=status, listings_checked=2,
        ))
        session.commit()


def _product(engine, *, due_ago: timedelta | None = None, failures: int = 0, active: bool = True, suffix: str = "1") -> None:
    with Session(engine) as session:
        user = User(email=f"p{suffix}@example.com", password_hash=hash_password("senha-validada-123"))
        product = Product(
            external_id=f"MLB12345678{suffix}", title="Fone", canonical_url="https://produto.mercadolivre.com.br/x",
            currency="BRL", price_context="regular", availability="available", lookup_status="located",
            last_attempt_status="temporary_error" if failures else "ok", failure_count=failures,
            next_check_at=None if due_ago is None else NOW - due_ago,
        )
        session.add_all([user, product])
        session.flush()
        session.add(TrackedProduct(user_id=user.id, product_id=product.id, active=active, active_since=NOW - timedelta(days=1)))
        session.commit()


def _evaluate(engine, settings: ReadinessSettings = SETTINGS) -> dict:
    return evaluate_readiness(engine, settings, now=NOW, expected_head=HEAD)


def test_all_signals_healthy(engine) -> None:
    _beat(engine)
    _product(engine, due_ago=timedelta(minutes=10))

    report = _evaluate(engine)

    assert report["status"] == "ok"
    assert {name: signal["status"] for name, signal in report["signals"].items()} == {
        "database": "ok", "migrations": "ok", "worker": "ok", "check_delay": "ok", "integration": "ok",
    }
    assert report["signals"]["worker"]["age_seconds"] == 60
    assert report["signals"]["worker"]["last_status"] == "ok"
    assert report["thresholds"] == {
        "worker_max_age_seconds": 900, "max_check_delay_seconds": 7200, "max_consecutive_failures": 3,
    }
    assert report["checked_at"] == "2026-12-03T12:00:00Z"


def test_waiting_integration_counts_as_alive_worker(engine) -> None:
    _beat(engine, status="waiting_integration")

    report = _evaluate(engine)

    assert report["signals"]["worker"]["status"] == "ok"
    assert report["signals"]["worker"]["last_status"] == "waiting_integration"
    assert report["status"] == "ok"


@pytest.mark.parametrize("setup", ["missing", "stale", "failed"])
def test_worker_signal_fails_and_recovers(engine, setup: str) -> None:
    if setup == "stale":
        _beat(engine, age=timedelta(seconds=901))
    elif setup == "failed":
        _beat(engine, status="failed")

    report = _evaluate(engine)
    assert report["status"] == "alert"
    assert report["signals"]["worker"]["status"] == "failed"

    _beat(engine)
    assert _evaluate(engine)["signals"]["worker"]["status"] == "ok"


def test_migration_behind_head_fails_and_shows_both_versions(engine) -> None:
    _beat(engine)
    with engine.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num = '20261202pricextremes'"))

    signal = _evaluate(engine)["signals"]["migrations"]

    assert signal == {"status": "failed", "applied": "20261202pricextremes", "expected": HEAD}


def test_missing_alembic_version_fails(engine) -> None:
    _beat(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE alembic_version"))

    assert _evaluate(engine)["signals"]["migrations"] == {"status": "failed", "applied": None, "expected": HEAD}


def test_overdue_active_product_fails_check_delay_and_recovers(engine) -> None:
    _beat(engine)
    _product(engine, due_ago=timedelta(hours=3), suffix="1")
    _product(engine, due_ago=timedelta(hours=5), active=False, suffix="2")
    _product(engine, due_ago=timedelta(minutes=30), suffix="3")

    signal = _evaluate(engine)["signals"]["check_delay"]
    assert signal == {"status": "failed", "overdue_products": 1, "max_delay_seconds": 10800}

    with engine.begin() as connection:
        connection.execute(text("UPDATE products SET next_check_at = :due"), {"due": NOW + timedelta(hours=1)})
    assert _evaluate(engine)["signals"]["check_delay"] == {"status": "ok", "overdue_products": 0, "max_delay_seconds": 0}


def test_consecutive_failures_at_threshold_fail_integration_and_success_recovers(engine) -> None:
    _beat(engine)
    _product(engine, failures=2, suffix="1")
    assert _evaluate(engine)["signals"]["integration"] == {"status": "ok", "failing_products": 0}

    _product(engine, failures=3, suffix="2")
    _product(engine, failures=9, active=False, suffix="3")
    assert _evaluate(engine)["signals"]["integration"] == {"status": "failed", "failing_products": 1}

    with engine.begin() as connection:
        connection.execute(text("UPDATE products SET failure_count = 0"))
    assert _evaluate(engine)["signals"]["integration"]["status"] == "ok"


def test_unavailable_database_reports_only_database_failure(caplog: pytest.LogCaptureFixture) -> None:
    broken = create_engine("postgresql+psycopg://user:s3cret@127.0.0.1:1/missing", connect_args={"connect_timeout": 1})

    report = evaluate_readiness(broken, SETTINGS, now=NOW, expected_head=HEAD)

    assert report["status"] == "alert"
    assert report["signals"] == {"database": {"status": "failed"}}
    assert "s3cret" not in json.dumps(report)
    assert "s3cret" not in caplog.text
    assert "127.0.0.1" not in caplog.text


def test_report_never_contains_secrets_or_personal_data(engine) -> None:
    _beat(engine)
    _product(engine, failures=5)

    dumped = json.dumps(_evaluate(engine))

    for forbidden in ("example.com", "postgresql", "password", "MLB", "token"):
        assert forbidden not in dumped


def test_settings_defaults_and_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("OPS_WORKER_MAX_AGE_SECONDS", "OPS_MAX_CHECK_DELAY_SECONDS", "OPS_MAX_CONSECUTIVE_FAILURES"):
        monkeypatch.delenv(name, raising=False)
    assert load_readiness_settings() == SETTINGS

    monkeypatch.setenv("OPS_WORKER_MAX_AGE_SECONDS", "5400")
    assert load_readiness_settings().worker_max_age_seconds == 5400


@pytest.mark.parametrize("name,value", [
    ("OPS_WORKER_MAX_AGE_SECONDS", "abc"),
    ("OPS_WORKER_MAX_AGE_SECONDS", "10"),
    ("OPS_MAX_CHECK_DELAY_SECONDS", "999999"),
    ("OPS_MAX_CONSECUTIVE_FAILURES", "0"),
])
def test_invalid_threshold_is_rejected_with_clear_message(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(ValueError, match=name):
        load_readiness_settings()


@pytest.mark.parametrize("status,code", [("ok", 0), ("alert", 1)])
def test_cli_prints_json_and_maps_exit_code(monkeypatch: pytest.MonkeyPatch, capsys, status: str, code: int) -> None:
    monkeypatch.setattr(readiness, "create_database_engine", lambda: "engine")
    monkeypatch.setattr(readiness, "evaluate_readiness", lambda *_a, **_k: {"status": status, "signals": {}})

    assert readiness.main([]) == code
    assert json.loads(capsys.readouterr().out)["status"] == status


def test_cli_rejects_invalid_configuration_with_exit_code_2(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    monkeypatch.setenv("OPS_MAX_CONSECUTIVE_FAILURES", "x")

    assert readiness.main([]) == 2
    assert "OPS_MAX_CONSECUTIVE_FAILURES" in capsys.readouterr().err


def test_cli_without_database_configuration_reports_alert(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    for name in ("DATABASE_URL", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    readiness.create_database_engine.cache_clear()

    assert readiness.main([]) == 1
    assert json.loads(capsys.readouterr().out)["signals"] == {"database": {"status": "failed"}}


def test_expected_head_comes_from_the_code_migrations() -> None:
    assert readiness.code_migration_head() == HEAD


def test_check_delay_is_paused_while_integration_awaits_authorization(engine) -> None:
    _beat(engine, status="waiting_integration")
    _product(engine, due_ago=timedelta(hours=5))

    report = _evaluate(engine)

    assert report["signals"]["check_delay"] == {"status": "paused", "overdue_products": 1, "max_delay_seconds": 18000}
    assert report["status"] == "ok"

    _beat(engine, status="ok")
    assert _evaluate(engine)["signals"]["check_delay"]["status"] == "failed"
