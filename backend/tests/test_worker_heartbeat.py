"""Spec 0067 — heartbeat do worker (AC06) e ciclo único (AC10)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.errors import ApiError
from app.monitoring import worker
from app.monitoring.models import WorkerHeartbeat

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.fixture
def engine():
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return engine


def _heartbeat(engine) -> WorkerHeartbeat | None:
    with Session(engine) as session:
        return session.scalar(select(WorkerHeartbeat).where(WorkerHeartbeat.name == "monitoring"))


def _clock(*instants: datetime):
    values = iter(instants)
    return lambda: next(values)


def test_successful_cycle_records_ok_heartbeat(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "build_marketplace_client", lambda: object())
    monkeypatch.setattr(worker, "run_cycle", lambda _session, _source: 4)

    status = worker.run_once(engine, clock=_clock(NOW, NOW + timedelta(seconds=7)))

    assert status == "ok"
    beat = _heartbeat(engine)
    assert beat.status == "ok"
    assert beat.listings_checked == 4
    assert beat.cycle_started_at.replace(tzinfo=UTC) == NOW
    assert beat.cycle_finished_at.replace(tzinfo=UTC) == NOW + timedelta(seconds=7)


def test_unconfigured_integration_records_waiting_heartbeat(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    def not_configured():
        raise ApiError(503, "integration_not_configured", "Integração indisponível no momento.")

    monkeypatch.setattr(worker, "build_marketplace_client", not_configured)

    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "waiting_integration"
    beat = _heartbeat(engine)
    assert beat.status == "waiting_integration"
    assert beat.listings_checked == 0


def test_integration_error_building_client_records_failed_heartbeat(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    def token_failure():
        raise ApiError(503, "integration_unavailable", "Integração indisponível no momento.")

    monkeypatch.setattr(worker, "build_marketplace_client", token_failure)

    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "failed"
    assert _heartbeat(engine).status == "failed"


def test_cycle_exception_records_failed_heartbeat_and_later_cycle_recovers(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "build_marketplace_client", lambda: object())

    def broken(_session, _source):
        raise RuntimeError("boom postgresql://user:secret@host/db")

    monkeypatch.setattr(worker, "run_cycle", broken)
    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "failed"
    assert _heartbeat(engine).status == "failed"

    monkeypatch.setattr(worker, "run_cycle", lambda _session, _source: 1)
    later = NOW + timedelta(minutes=30)
    assert worker.run_once(engine, clock=_clock(later, later)) == "ok"
    beat = _heartbeat(engine)
    assert beat.status == "ok"
    assert beat.cycle_finished_at.replace(tzinfo=UTC) == later
    with Session(engine) as session:
        assert len(session.scalars(select(WorkerHeartbeat)).all()) == 1


def test_heartbeat_write_failure_does_not_raise(engine, monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    monkeypatch.setattr(worker, "build_marketplace_client", lambda: object())
    monkeypatch.setattr(worker, "run_cycle", lambda _session, _source: 0)
    WorkerHeartbeat.__table__.drop(engine)

    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "ok"
    assert "heartbeat" in caplog.text.lower()


@pytest.mark.parametrize("status,code", [("ok", 0), ("waiting_integration", 0), ("failed", 1)])
def test_once_flag_runs_a_single_cycle_and_maps_exit_code(monkeypatch: pytest.MonkeyPatch, status: str, code: int) -> None:
    calls = []
    monkeypatch.setattr(worker, "create_database_engine", lambda: "engine")
    monkeypatch.setattr(
        worker, "run_once_recorded",
        lambda bind: calls.append(bind) or worker.CycleResult(status, heartbeat_recorded=True),
    )

    assert worker.main(["--once"]) == code
    assert calls == ["engine"]


def test_unexpected_error_building_client_records_failed_heartbeat(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    def crash():
        raise OSError("rede")

    monkeypatch.setattr(worker, "build_marketplace_client", crash)

    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "failed"
    assert _heartbeat(engine).status == "failed"


def test_missing_operator_account_with_flag_on_is_a_failed_cycle(engine, monkeypatch: pytest.MonkeyPatch) -> None:
    # Flag ligado sem conta operadora exige ação (autorizar a conta): é falha, não espera.
    def auth_required():
        raise ApiError(503, "integration_auth_required", "Integração indisponível no momento.")

    monkeypatch.setattr(worker, "build_marketplace_client", auth_required)

    assert worker.run_once(engine, clock=_clock(NOW, NOW)) == "failed"
    assert _heartbeat(engine).status == "failed"


def test_once_fails_when_heartbeat_cannot_be_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    broken = create_engine("postgresql+psycopg://user:s3cret@127.0.0.1:1/missing", connect_args={"connect_timeout": 1})
    monkeypatch.setattr(worker, "create_database_engine", lambda: broken)

    def not_configured():
        raise ApiError(503, "integration_not_configured", "Integração indisponível no momento.")

    monkeypatch.setattr(worker, "build_marketplace_client", not_configured)

    assert worker.main(["--once"]) == 1


def test_continuous_worker_survives_a_failed_cycle(monkeypatch: pytest.MonkeyPatch) -> None:
    outcomes = iter(["failed", "ok", "stop"])
    calls = []

    def fake_run_once(_bind):
        outcome = next(outcomes)
        if outcome == "stop":
            raise KeyboardInterrupt
        calls.append(outcome)
        return worker.CycleResult(outcome, heartbeat_recorded=True)

    monkeypatch.setattr(worker, "create_database_engine", lambda: "engine")
    monkeypatch.setattr(worker, "run_once_recorded", fake_run_once)
    monkeypatch.setattr(worker.time, "sleep", lambda _seconds: None)

    with pytest.raises(KeyboardInterrupt):
        worker.main([])
    assert calls == ["failed", "ok"]
