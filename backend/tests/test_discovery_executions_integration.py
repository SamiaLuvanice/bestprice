"""Execução de uma janela de ofertas em PostgreSQL real (spec 0087): HTTP, retomada e concorrência."""

import logging
import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import get_session
from app.discovery import executions, routes
from app.discovery.repository import purge_expired_discovery
from app.main import app
from tests.discovery_support import (
    DISCOVERY_TABLES,
    EXAMPLES,
    PERSONAL_TABLES,
    example,
    migrated_engine,
    rows,
    seed_personal_data,
    snapshot,
)

BASE = "/api/internal/discovery/v1/executions"
TOKEN = "execution-token-" + "k" * 32
START = datetime(2026, 12, 23, 17, 0, 1, 250000, tzinfo=UTC)
WINDOW = "2026-12-23T17:00:00Z"
EXECUTION_ID = "synthetic-20261223T170000Z"
DATA_TABLES = tuple(table for table in DISCOVERY_TABLES if table != "discovery_request_attempts")


@pytest.fixture
def clock():
    return {"now": START}


@pytest.fixture
def engine(monkeypatch, tmp_path, clock):
    engine = migrated_engine(monkeypatch)
    for name in ("batch-1.json", "batch-2.json"):
        shutil.copy(EXAMPLES / name, tmp_path / name)
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "local")

    def session():
        with Session(engine) as opened:
            yield opened

    runner = executions.Runner(lambda: Session(engine), lambda: clock["now"])
    app.dependency_overrides[get_session] = session
    app.dependency_overrides[routes.current_time] = lambda: clock["now"]
    app.dependency_overrides[routes.get_runner] = lambda: runner
    yield engine
    for dependency in (get_session, routes.current_time, routes.get_runner):
        app.dependency_overrides.pop(dependency, None)
    engine.dispose()


def start(window=WINDOW, **changes):
    body = {"version": 1, "source": "synthetic", "window": window, **changes}
    return TestClient(app).post(BASE, json=body, headers={"Authorization": f"Bearer {TOKEN}"})


def read(execution_id=EXECUTION_ID):
    return TestClient(app).get(f"{BASE}/{execution_id}", headers={"Authorization": f"Bearer {TOKEN}"})


def test_execution_processes_both_batches_with_the_contract_counts(engine):
    seed_personal_data(engine)
    personal = snapshot(engine, PERSONAL_TABLES)
    accepted = start()
    assert accepted.status_code == 202
    assert accepted.json() == {
        "version": 1, "source": "synthetic", "execution_id": EXECUTION_ID, "window": WINDOW,
        "status": "running", "attempt": 1, "started_at": "2026-12-23T17:00:01Z", "finished_at": None,
        "batches_total": 0, "batches": [], "counts": {}, "error": None,
    }
    done = read()
    body = done.json()
    assert (done.status_code, body["status"], body["error"], body["batches_total"]) == (200, "partial", None, 2)
    assert body["finished_at"] == "2026-12-23T17:00:01Z"
    assert body["batches"] == [
        {"run_id": f"{EXECUTION_ID}-1", "counts": example("result-1")["counts"]},
        {"run_id": f"{EXECUTION_ID}-2", "counts": example("result-2")["counts"]},
    ]
    assert body["counts"] == {**example("result-1")["counts"], **example("result-2")["counts"]}
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 4
    assert snapshot(engine, PERSONAL_TABLES) == personal


def test_same_window_returns_the_stored_execution_without_effect(engine, clock):
    start()
    before = snapshot(engine, DATA_TABLES)
    clock["now"] = START + timedelta(minutes=40)
    again = start()
    assert (again.status_code, again.json()) == (200, read().json())
    assert snapshot(engine, DATA_TABLES) == before


def test_next_window_is_a_new_execution_without_repeated_observations(engine, clock):
    start()
    clock["now"] = START + timedelta(hours=1)
    assert start("2026-12-23T18:00:00Z").status_code == 202
    assert rows(engine, "SELECT count(*) FROM discovery_executions") == [(2,)]
    assert rows(engine, "SELECT count(*) FROM discovery_offers") == [(4,)]
    duplicated = "SELECT 1 FROM discovery_price_observations GROUP BY offer_id, observed_at HAVING count(*) > 1"
    assert rows(engine, duplicated) == []


def test_execution_without_refusals_succeeds(engine, tmp_path):
    (tmp_path / "batch-1.json").unlink()
    start()
    assert (read().json()["status"], read().json()["counts"]) == ("succeeded", {"first": 2})


def test_simultaneous_requests_create_a_single_execution(engine):
    with ThreadPoolExecutor(6) as pool:
        responses = list(pool.map(lambda _: start(), range(6)))
    assert {response.status_code for response in responses} <= {200, 202}
    assert rows(engine, "SELECT attempt, status FROM discovery_executions") == [(1, "partial")]
    assert rows(engine, "SELECT count(*) FROM discovery_runs") == [(2,)]


class ProcessKilled(BaseException):
    """Simula a queda do processo: nada depois dela roda, nem o registro da falha."""


def test_crash_after_the_first_batch_is_resumed_with_the_same_key(engine, clock, monkeypatch):
    original = executions.receive_batch

    def crash_after_commit(session, batch, digest, now):
        original(session, batch, digest, now)
        raise ProcessKilled

    monkeypatch.setattr(executions, "receive_batch", crash_after_commit)
    with pytest.raises(ProcessKilled):
        start()
    monkeypatch.setattr(executions, "receive_batch", original)
    assert rows(engine, "SELECT count(*) FROM discovery_runs") == [(1,)]
    assert read().json()["status"] == "running"
    assert start().status_code == 202 and read().json()["attempt"] == 1  # prazo vigente: ninguém processa em dobro

    clock["now"] = START + timedelta(seconds=60)
    interrupted = read().json()
    assert (interrupted["status"], interrupted["error"]) == ("failed", "interrupted")
    assert start().status_code == 202
    body = read().json()
    assert (body["status"], body["attempt"], body["started_at"]) == ("partial", 2, "2026-12-23T17:00:01Z")
    assert [batch["counts"] for batch in body["batches"]] == [
        example("result-1")["counts"], example("result-2")["counts"],
    ]
    assert rows(engine, "SELECT count(*) FROM discovery_runs") == [(2,)]
    assert rows(engine, "SELECT count(*) FROM discovery_price_observations") == [(4,)]


def test_a_superseded_attempt_cannot_overwrite_the_new_one(engine, clock):
    start()
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_executions SET attempt = 2, status = 'running', finished_at = NULL"))
    executions.Runner(lambda: Session(engine), lambda: clock["now"])(EXECUTION_ID, 1, EXAMPLES)
    assert rows(engine, "SELECT attempt, status FROM discovery_executions") == [(2, "running")]


def test_unavailable_source_fails_and_the_same_window_can_be_retried(engine, tmp_path):
    (tmp_path / "batch-2.json").rename(tmp_path / "guardado")
    (tmp_path / "batch-1.json").rename(tmp_path / "guardado-1")
    start()
    assert (read().json()["status"], read().json()["error"]) == ("failed", "source_unavailable")
    (tmp_path / "guardado").rename(tmp_path / "batch-2.json")
    (tmp_path / "guardado-1").rename(tmp_path / "batch-1.json")
    assert start().status_code == 202
    assert (read().json()["status"], read().json()["attempt"]) == ("partial", 2)


def test_storage_failure_is_recorded_as_unavailable(engine, monkeypatch):
    def broken(*_args):
        raise OperationalError("select", {}, Exception("queda"))

    monkeypatch.setattr(executions, "receive_batch", broken)
    start()
    assert (read().json()["status"], read().json()["error"]) == ("failed", "source_unavailable")


def test_changed_content_after_a_partial_run_is_a_conflict_that_is_not_retried(engine, clock):
    start()
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_runs SET content_hash = 'outro'"))
        connection.execute(text("UPDATE discovery_executions SET status = 'failed', error = 'source_unavailable'"))
    assert start().status_code == 202
    assert (read().json()["status"], read().json()["error"]) == ("failed", "run_conflict")
    refused = start()
    assert (refused.status_code, refused.json()["code"]) == (409, "run_conflict")
    assert read().json()["attempt"] == 2


@pytest.mark.parametrize("window", [
    "2026-12-23T17:30:00Z", "2026-12-23T17:00:00", "2026-12-23T18:00:00Z", "2026-12-16T17:00:00Z", "2026-02-30T10:00:00Z", 17,
])
def test_window_outside_the_rules_is_refused_without_effect(engine, window):
    response = start(window)
    assert (response.status_code, response.json()["code"], response.json()["field"]) == (422, "invalid_field", "window")
    assert rows(engine, "SELECT 1 FROM discovery_executions") == []


def test_window_tolerates_a_small_clock_difference(engine, clock):
    clock["now"] = datetime(2026, 12, 23, 16, 55, tzinfo=UTC)
    assert start().status_code == 202


def test_unknown_execution_is_404(engine):
    response = read("synthetic-20200101T000000Z")
    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_retention_removes_old_executions_only(engine, clock):
    start()
    clock["now"] = START + timedelta(days=6)
    start("2026-12-29T17:00:00Z")
    with Session(engine) as session:
        purge_expired_discovery(session, START.replace(microsecond=0) + timedelta(days=7), timedelta(days=7))
        session.commit()
    assert rows(engine, "SELECT started_at FROM discovery_executions") == [
        (START.replace(microsecond=0) + timedelta(days=6),),
    ]


def test_log_correlates_the_execution_without_the_credential_or_the_load(engine, caplog):
    with caplog.at_level(logging.INFO):
        start()
    finished = [record.getMessage() for record in caplog.records if "discovery execution" in record.getMessage()]
    assert any(EXECUTION_ID in message and "partial" in message for message in finished)
    assert TOKEN not in caplog.text and "ofertas.invalid" not in caplog.text and "Fone" not in caplog.text


def begin_together(engine, now, workers=8):
    """Chama `begin` direto, sem o limitador, que serializaria os pedidos antes da corrida."""
    barrier = Barrier(workers)

    def attempt(_):
        with Session(engine) as session:
            session.connection()
            barrier.wait()
            return executions.begin(session, "synthetic", datetime(2026, 12, 23, 17, tzinfo=UTC), now)[1]

    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(attempt, range(workers)))


def test_only_one_concurrent_request_creates_or_resumes_the_window(engine):
    for _ in range(5):
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE discovery_executions"))
        assert begin_together(engine, START).count(True) == 1
        assert begin_together(engine, START + timedelta(seconds=60)).count(True) == 1
        assert rows(engine, "SELECT attempt FROM discovery_executions") == [(2,)]


def test_each_batch_renews_the_lease_of_a_slow_execution(engine, clock, monkeypatch):
    original, seen = executions.receive_batch, []

    def slow(session, batch, digest, now):
        clock["now"] += timedelta(seconds=40)
        seen.append(read().json()["status"])
        return original(session, batch, digest, now)

    monkeypatch.setattr(executions, "receive_batch", slow)
    start()
    assert seen == ["running", "running"]


def test_a_late_resume_refuses_offers_that_expired_meanwhile(engine, clock, tmp_path):
    for name in ("batch-1.json", "batch-2.json"):
        (tmp_path / name).rename(tmp_path / f"fora-{name}")
    start()
    for name in ("batch-1.json", "batch-2.json"):
        (tmp_path / f"fora-{name}").rename(tmp_path / name)
    clock["now"] = START + timedelta(hours=2)
    start()
    body = read().json()
    assert (body["status"], "first" in body["counts"], body["counts"]["expired"]) == ("partial", False, 10)
    assert rows(engine, "SELECT 1 FROM discovery_offers") == []


def test_an_unexpected_error_is_recorded_without_its_message(engine, monkeypatch, caplog):
    def broken(*_args):
        raise KeyError("valor-sentinela")

    monkeypatch.setattr(executions, "receive_batch", broken)
    with caplog.at_level(logging.INFO):
        start()
    assert (read().json()["status"], read().json()["error"]) == ("failed", "internal_error")
    assert "KeyError" in caplog.text and "valor-sentinela" not in caplog.text


def test_a_superseded_attempt_does_not_log_a_result(engine, clock, caplog):
    start()
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_executions SET attempt = 2"))
    with caplog.at_level(logging.INFO):
        caplog.clear()
        executions.Runner(lambda: Session(engine), lambda: clock["now"])(EXECUTION_ID, 1, EXAMPLES)
    assert "superseded" in caplog.text and "finished" not in caplog.text


def test_an_identifier_outside_the_format_is_404(engine):
    assert [read(value).status_code for value in ("a%00b", "synthetic-x", "x" * 500)] == [404, 404, 404]
