"""Entrada interna de ponta a ponta com PostgreSQL real (spec 0086): HTTP, banco, limite e falha."""

import json
import logging
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_session
from app.discovery import limiter, routes
from app.main import app
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    at,
    example,
    migrated_engine,
    rows,
    seed_personal_data,
    snapshot,
)

URL = "/api/internal/discovery/v1/batches"
TOKEN = "integration-token-" + "k" * 32
CLOCK = {"now": at(10)}


@pytest.fixture
def engine(monkeypatch):
    engine = migrated_engine(monkeypatch)
    seed_personal_data(engine)
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "local")
    CLOCK["now"] = at(10)

    def session():
        with Session(engine) as opened:
            yield opened

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[routes.current_time] = lambda: CLOCK["now"]
    yield engine
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(routes.current_time, None)
    engine.dispose()


def post(document, token=TOKEN):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return TestClient(app).post(URL, content=json.dumps(document), headers=headers)


def test_two_batches_and_resend_over_http_match_the_reference_files(engine):
    personal = snapshot(engine, PERSONAL_TABLES)
    first = post(example("batch-1"))
    assert (first.status_code, first.json()) == (200, example("result-1"))
    CLOCK["now"] = at(10, 5)
    resent = post(example("batch-1"))
    assert (resent.status_code, resent.json()) == (200, example("result-1"))
    assert len(rows(engine, "SELECT 1 FROM discovery_runs")) == 1
    CLOCK["now"] = at(10, 30)
    second = post(example("batch-2"))
    assert (second.status_code, second.json()) == (200, example("result-2"))
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 4
    assert snapshot(engine, PERSONAL_TABLES) == personal


def test_conflict_over_http_has_no_effect(engine):
    post(example("batch-1"))
    before = snapshot(engine, DISCOVERY_TABLES[:4])
    changed = example("batch-1")
    changed["items"][0]["price"] = "1.00"
    response = post(changed)
    assert (response.status_code, response.json()["code"]) == (409, "run_conflict")
    assert snapshot(engine, DISCOVERY_TABLES[:4]) == before


def test_refused_requests_write_no_data_and_only_authenticated_ones_spend_the_rate_limit(engine):
    before = snapshot(engine, DISCOVERY_TABLES)
    assert post(example("batch-1"), token=None).status_code == 401
    assert post(example("batch-1"), token="errado-" + "e" * 32).status_code == 403
    assert post({**example("batch-1"), "version": 2}, token=TOKEN).status_code == 422
    after = snapshot(engine, DISCOVERY_TABLES)
    # Só o pedido autenticado da 422 contou no limite; as tabelas de dados seguem vazias.
    assert {t: after[t] for t in DISCOVERY_TABLES[:4]} == {t: before[t] for t in DISCOVERY_TABLES[:4]}
    assert after["discovery_request_attempts"][0] == 1


def test_the_31st_request_in_a_minute_is_429_and_a_later_window_recovers(engine):
    codes = [post({**example("batch-1"), "version": 2}).status_code for _ in range(30)]
    assert codes == [422] * 30
    limited = post(example("batch-1"))
    assert (limited.status_code, limited.json()["code"]) == (429, "rate_limited")
    assert int(limited.headers["retry-after"]) >= 1
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []  # o pedido recusado não gravou
    CLOCK["now"] = at(10) + timedelta(seconds=61)
    assert post(example("batch-1")).status_code == 200


def test_sliding_window_frees_exactly_one_minute_after_the_oldest_attempt(engine):
    for second in range(30):
        with Session(engine) as session:
            limiter.check_and_record(session, at(10, 0, second), 30)
    with Session(engine) as session, pytest.raises(Exception) as error:
        limiter.check_and_record(session, at(10, 0, 30), 30)
    assert (error.value.status_code, error.value.retry_after_seconds) == (429, 30)
    with Session(engine) as session:
        limiter.check_and_record(session, at(10, 1, 0), 30)  # a primeira tentativa saiu da janela


def test_a_storage_failure_over_http_is_503_and_the_same_key_works_after(engine, monkeypatch):
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE discovery_run_items RENAME TO discovery_run_items_off"))
    try:
        failed = post(example("batch-1"))
    finally:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE discovery_run_items_off RENAME TO discovery_run_items"))
    assert (failed.status_code, failed.json()["code"]) == (503, "source_unavailable")
    for table in DISCOVERY_TABLES[:4]:
        assert rows(engine, f"SELECT 1 FROM {table}") == []
    recovered = post(example("batch-1"))
    assert (recovered.status_code, recovered.json()) == (200, example("result-1"))


def test_each_refusal_after_the_limit_check_spends_one_unit(engine):
    padded = json.dumps(example("batch-1")).encode().ljust(262144) + b" "
    headers = {"Authorization": f"Bearer {TOKEN}"}
    client = TestClient(app)
    assert client.post(URL, content=padded, headers=headers).status_code == 413
    assert client.post(URL, content="{truncado", headers=headers).status_code == 400
    assert client.post(URL, content=json.dumps({**example("batch-1"), "version": 2}), headers=headers).status_code == 422
    assert client.post(URL, content=json.dumps({**example("batch-1"), "run_id": " "}), headers=headers).status_code == 422
    assert rows(engine, "SELECT count(*) FROM discovery_request_attempts") == [(4,)]
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []


def test_the_batch_log_has_run_source_and_counts_but_no_secret_or_payload(engine, caplog):
    document = example("batch-1")
    document["items"][0]["title"] = "TITULO-SENTINELA"
    with caplog.at_level(logging.DEBUG):
        post(document)  # aceito, pelo serviço real
        post(document, token="errado-" + TOKEN)  # 403
        post(document, token=None)  # 401
        post({**document, "version": 2})  # 422
    messages = [r.getMessage() for r in caplog.records if r.name == "uvicorn.error.discovery"]
    assert len(messages) == 1 and "lote-1" in messages[0] and "synthetic" in messages[0] and "first" in messages[0]
    for sentinel in (TOKEN, "errado-" + TOKEN, "TITULO-SENTINELA", "ofertas.invalid"):
        assert sentinel not in caplog.text


def test_a_refused_source_spends_a_unit_and_a_corrected_batch_can_reuse_the_key(engine, monkeypatch):
    bad = example("batch-1")
    bad["items"][0]["currency"] = "USD"
    assert post(bad).status_code == 422
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []
    fixed = post(example("batch-1"))  # a mesma chave, agora corrigida
    assert (fixed.status_code, fixed.json()) == (200, example("result-1"))
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "false")
    before = rows(engine, "SELECT count(*) FROM discovery_request_attempts")[0][0]
    assert post({**example("batch-1"), "run_id": "outra"}).json()["code"] == "synthetic_forbidden"
    assert rows(engine, "SELECT count(*) FROM discovery_request_attempts")[0][0] == before + 1
    assert rows(engine, "SELECT 1 FROM discovery_runs WHERE run_id = 'outra'") == []
