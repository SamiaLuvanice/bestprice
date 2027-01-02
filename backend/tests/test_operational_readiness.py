"""Spec 0067 — sinais de prontidão operacional (AC01–AC04), revistos pela 0101 (AC05)."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.models import User
from app.auth.security import hash_password
from app.db import Base
from app.monitoring.models import WorkerHeartbeat
from app.operations import readiness
from app.operations.readiness import evaluate_readiness
from app.products.models import Product, TrackedProduct

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
HEAD = "20261225offerfavorites"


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


def _evaluate(engine) -> dict:
    return evaluate_readiness(engine, now=NOW, expected_head=HEAD)


def test_database_and_migrations_are_the_only_signals(engine) -> None:
    assert _evaluate(engine) == {
        "status": "ok",
        "checked_at": "2026-12-03T12:00:00Z",
        "signals": {
            "database": {"status": "ok"},
            "migrations": {"status": "ok", "applied": HEAD, "expected": HEAD},
        },
    }


@pytest.mark.parametrize("state", ["sem ciclo", "ciclo antigo", "ciclo com erro", "atraso", "falhas"])
def test_monitoring_state_does_not_raise_an_alert(engine, state: str) -> None:
    if state == "ciclo antigo":
        _beat(engine, age=timedelta(days=30))
    elif state == "ciclo com erro":
        _beat(engine, status="failed")
    elif state == "atraso":
        _product(engine, due_ago=timedelta(days=30))
    elif state == "falhas":
        _product(engine, failures=99)

    assert _evaluate(engine)["status"] == "ok"


def test_old_thresholds_in_the_environment_are_ignored(engine, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """O workflow mantém as variáveis OPS_* enquanto Stage executa a checagem anterior (AC07)."""
    monkeypatch.setenv("OPS_WORKER_MAX_AGE_SECONDS", "inválido")
    monkeypatch.setattr(readiness, "create_database_engine", lambda: engine)

    assert readiness.main([]) == 0
    assert set(json.loads(capsys.readouterr().out)["signals"]) == {"database", "migrations"}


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


def test_unavailable_database_reports_only_database_failure(caplog: pytest.LogCaptureFixture) -> None:
    broken = create_engine("postgresql+psycopg://user:s3cret@127.0.0.1:1/missing", connect_args={"connect_timeout": 1})

    report = evaluate_readiness(broken, now=NOW, expected_head=HEAD)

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


@pytest.mark.parametrize("status,code", [("ok", 0), ("alert", 1)])
def test_cli_prints_json_and_maps_exit_code(monkeypatch: pytest.MonkeyPatch, capsys, status: str, code: int) -> None:
    monkeypatch.setattr(readiness, "create_database_engine", lambda: "engine")
    monkeypatch.setattr(readiness, "evaluate_readiness", lambda *_a, **_k: {"status": status, "signals": {}})

    assert readiness.main([]) == code
    assert json.loads(capsys.readouterr().out)["status"] == status


def test_cli_without_database_configuration_reports_alert(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    for name in ("DATABASE_URL", "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    readiness.create_database_engine.cache_clear()

    assert readiness.main([]) == 1
    assert json.loads(capsys.readouterr().out)["signals"] == {"database": {"status": "failed"}}


def test_expected_head_comes_from_the_code_migrations() -> None:
    assert readiness.code_migration_head() == HEAD
