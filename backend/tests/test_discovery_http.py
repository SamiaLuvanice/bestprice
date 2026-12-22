"""Contrato HTTP da entrada interna de lotes (spec 0086). A fronteira do banco é um dublê: nada aqui grava."""

import json
import logging
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db import get_session
from app.discovery import errors, routes
from app.discovery.settings import discovery_settings
from app.main import app
from tests.discovery_support import at, example

URL = "/api/internal/discovery/v1/batches"
TOKEN = "service-token-" + "x" * 32
SENTINEL_TOKEN = "sentinela-credencial-" + "z" * 24
LIMIT = 262144


@pytest.fixture
def calls(monkeypatch):
    """Liga a descoberta e troca a gravação e o limite por dublês que registram as chamadas."""
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "local")
    record = {"limiter": 0, "store": [], "session": MagicMock()}

    def limiter(_session, _now, _settings):
        record["limiter"] += 1
        if record.get("limited"):
            raise errors.rate_limited(record["limited"])

    def store(_session, batch, digest, _now):
        record["store"].append((batch.run_id, digest))
        if record.get("fail"):
            raise record["fail"]
        return {"stored": batch.run_id}

    monkeypatch.setattr(routes, "_check_rate_limit", limiter)
    monkeypatch.setattr(routes, "_store", store)
    app.dependency_overrides[get_session] = lambda: record["session"]
    app.dependency_overrides[routes.current_time] = lambda: at(10)
    yield record
    app.dependency_overrides.pop(get_session, None)
    app.dependency_overrides.pop(routes.current_time, None)


@pytest.fixture
def client():
    return TestClient(app)


def post(client, content=None, token=TOKEN, **kwargs):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = json.dumps(example("batch-1")) if content is None else content
    return client.post(URL, content=body, headers=headers, **kwargs)


def expected_error(code):
    return next(item for item in example("errors") if item["body"]["code"] == code)


def assert_error(response, code):
    item = expected_error(code)
    assert (response.status_code, response.json()) == (item["status"], item["body"])


def test_valid_batch_reaches_the_store_with_a_content_hash(client, calls):
    response = post(client)
    assert response.status_code == 200 and response.json() == {"stored": "lote-1"}
    assert calls["limiter"] == 1 and [run for run, _ in calls["store"]] == ["lote-1"]
    assert len(calls["store"][0][1]) == 64


def test_property_order_does_not_change_the_content_hash(client, calls):
    original = example("batch-1")
    post(client, json.dumps(original))
    post(client, json.dumps({key: original[key] for key in reversed(list(original))}))
    assert calls["store"][0][1] == calls["store"][1][1]


def test_discovery_is_disabled_by_default_and_nothing_is_touched(client, calls, monkeypatch):
    monkeypatch.delenv("DISCOVERY_ENABLED")
    assert_error(post(client), "disabled")
    assert calls["limiter"] == 0 and calls["store"] == []


def test_missing_credential_is_401_and_does_not_spend_the_rate_limit(client, calls):
    assert_error(post(client, token=None), "unauthenticated")
    assert calls["limiter"] == 0 and calls["store"] == []


@pytest.mark.parametrize("header", ["Basic abc", "Bearer ", "Bearer", TOKEN])
def test_malformed_authorization_is_401(client, calls, header):
    response = client.post(URL, content="{}", headers={"Authorization": header})
    assert_error(response, "unauthenticated")


def test_wrong_credential_is_403_without_effect(client, calls):
    assert_error(post(client, token="outro-token-" + "y" * 32), "forbidden")
    assert calls["limiter"] == 0 and calls["store"] == []


def test_user_session_without_the_service_credential_is_403(client, calls):
    client.cookies.set("bestprice_session", "qualquer-valor")
    response = client.post(URL, content=json.dumps(example("batch-1")))
    assert_error(response, "forbidden")
    assert calls["limiter"] == 0 and calls["store"] == []


def test_rate_limit_returns_429_with_retry_after(client, calls):
    calls["limited"] = 12
    response = post(client)
    assert_error(response, "rate_limited")
    assert response.headers["retry-after"] == "12" and calls["store"] == []


def test_body_limit_accepts_262144_bytes_and_refuses_one_more(client, calls):
    padded = json.dumps(example("batch-1")).encode().ljust(LIMIT)
    assert len(padded) == LIMIT and post(client, padded).status_code == 200
    assert_error(post(client, padded + b" "), "payload_too_large")
    assert len(calls["store"]) == 1


def test_body_limit_counts_the_stream_when_there_is_no_content_length(client, calls):
    def chunks():
        yield b" " * (LIMIT // 2)
        yield b" " * (LIMIT // 2 + 1)

    response = client.post(URL, content=chunks(), headers={"Authorization": f"Bearer {TOKEN}"})
    assert_error(response, "payload_too_large")
    assert calls["store"] == []


def test_truncated_json_is_400(client, calls):
    assert_error(post(client, '{"version": 1, "items": ['), "invalid_json")
    assert_error(post(client, b"\xff\xfe"), "invalid_json")
    assert calls["store"] == []


def test_version_2_is_unsupported(client, calls):
    assert_error(post(client, json.dumps({**example("batch-1"), "version": 2})), "unsupported_version")


@pytest.mark.parametrize("mutate,field", [
    (lambda d: d["items"][0].update(price=100), "items.0.price"),
    (lambda d: d["items"][0].update(currency="USD"), "items.0.currency"),
    (lambda d: d["items"][0].update(observed_at="2027-01-15T10:00:00"), "items.0.observed_at"),
    (lambda d: d["items"][0].update(extra="não previsto"), "items.0.extra"),
    (lambda d: d["items"][0].pop("seller_id"), "items.0.seller_id"),
    (lambda d: d.update(items=[]), "items"),
    (lambda d: d.update(items=d["items"][:1] * 101), "items"),
    (lambda d: d.update(source="official"), "source"),
    (lambda d: d.update(run_id=" "), "run_id"),
    (lambda d: d.pop("version"), "version"),
])
def test_invalid_body_is_422_with_the_field_and_no_echo(client, calls, mutate, field):
    document = example("batch-1")
    mutate(document)
    response = post(client, json.dumps(document))
    assert response.status_code == 422
    assert response.json() == {"code": "invalid_field", "field": field, "message": "Valor inválido ou ausente."}
    assert calls["store"] == []


def test_a_non_object_document_is_422(client, calls):
    assert post(client, "[1, 2]").status_code == 422


def test_100_items_are_accepted(client, calls):
    document = example("batch-1")
    document["items"] = document["items"][:1] * 100
    assert post(client, json.dumps(document)).status_code == 200


@pytest.mark.parametrize("env", [
    {"DISCOVERY_SYNTHETIC_ENABLED": "false"}, {"APP_ENV": "stage"}, {"APP_ENV": "production"},
])
def test_synthetic_source_is_forbidden_outside_the_demonstration(client, calls, monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert_error(post(client), "synthetic_forbidden")
    assert calls["store"] == []


def test_storage_failure_is_503_source_unavailable_and_rolls_back(client, calls):
    calls["fail"] = OperationalError("SELECT secreto", {}, Exception("senha=abc"))
    response = post(client)
    assert_error(response, "source_unavailable")
    assert "secreto" not in response.text and "senha" not in response.text
    calls["session"].rollback.assert_called()


def test_logs_never_carry_credentials_payload_or_destinations(client, calls, caplog, monkeypatch):
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", SENTINEL_TOKEN)
    document = example("batch-1")
    document["items"][0]["title"] = "TITULO-SENTINELA"
    document["items"][0]["destination"] = "https://ofertas.invalid/destino-sentinela"
    with caplog.at_level(logging.DEBUG):
        post(client, json.dumps(document), token=SENTINEL_TOKEN)  # aceito
        post(client, json.dumps(document), token="errado-" + SENTINEL_TOKEN)  # 403
        post(client, json.dumps(document), token=None)  # 401
        calls["limited"] = 5
        post(client, json.dumps(document), token=SENTINEL_TOKEN)  # 429
        calls["limited"] = 0
        post(client, json.dumps({**document, "version": 2}), token=SENTINEL_TOKEN)  # 422
    logged = caplog.text
    for sentinel in (SENTINEL_TOKEN, "TITULO-SENTINELA", "destino-sentinela"):
        assert sentinel not in logged


def test_settings_require_a_long_service_token_when_enabled_without_echoing_it(monkeypatch):
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", "curto-demais")
    with pytest.raises(RuntimeError) as error:
        discovery_settings()
    assert "curto-demais" not in str(error.value)
    monkeypatch.delenv("DISCOVERY_SERVICE_TOKEN")
    with pytest.raises(RuntimeError):
        discovery_settings()


def test_settings_default_to_disabled_without_requiring_a_token(monkeypatch):
    for name in ("DISCOVERY_ENABLED", "DISCOVERY_SERVICE_TOKEN", "DISCOVERY_SYNTHETIC_ENABLED"):
        monkeypatch.delenv(name, raising=False)
    settings = discovery_settings()
    assert not settings.enabled and not settings.synthetic_allowed
    assert settings.rate_limit_per_minute == 30 and settings.retention.days == 7


@pytest.mark.parametrize("path", [
    ("run_id",), ("items", 0, "title"), ("items", 0, "category"), ("items", 0, "external_id"),
    ("items", 0, "seller_id"), ("items", 0, "destination"),
])
def test_nul_characters_are_422_and_never_reach_the_database(client, calls, path):
    document = example("batch-1")
    target = document
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = "a\u0000b"
    response = post(client, json.dumps(document))
    expected = ".".join(str(part) for part in path)
    assert (response.status_code, response.json()["code"], response.json()["field"]) == (422, "invalid_field", expected)
    assert calls["store"] == []


def test_deeply_nested_json_is_400_not_a_server_error(client, calls):
    assert_error(post(client, "[" * 100000), "invalid_json")


def test_non_ascii_content_length_digits_do_not_crash(client, calls):
    response = client.post(
        URL, content=b"{}", headers={"Authorization": f"Bearer {TOKEN}", "Content-Length": "\u00b2".encode("latin-1")},
    )
    assert response.status_code < 500


@pytest.mark.parametrize("version", [True, 1.0, "1", None])
def test_version_must_be_the_integer_one(client, calls, version):
    response = post(client, json.dumps({**example("batch-1"), "version": version}))
    assert (response.status_code, response.json()["code"], response.json()["field"]) == (422, "invalid_field", "version")
    assert calls["store"] == []


@pytest.mark.parametrize("encoding", ["utf-16", "utf-32", "utf-8-sig"])
def test_only_plain_utf8_is_accepted(client, calls, encoding):
    assert_error(post(client, json.dumps(example("batch-1")).encode(encoding)), "invalid_json")
    assert calls["store"] == []


def test_the_reported_field_name_is_truncated(client, calls):
    document = example("batch-1")
    document["items"][0]["x" * 5000] = 1
    response = post(client, json.dumps(document))
    assert response.status_code == 422 and len(response.json()["field"]) <= 200
    assert len(response.content) < 1000
