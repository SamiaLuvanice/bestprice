"""Ordem de recusa das execuções (spec 0087). A fronteira do banco é um dublê: nada aqui grava."""

import subprocess
import sys
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db import get_session
from app.discovery import errors, routes
from app.main import app
from tests.discovery_support import at

BASE = "/api/internal/discovery/v1/executions"
TOKEN = "service-token-" + "x" * 32
BODY = {"version": 1, "source": "synthetic", "window": "2027-01-15T10:00:00Z"}
VIEW = {"status": "running"}


@pytest.fixture
def calls(monkeypatch):
    for name, value in {
        "DISCOVERY_ENABLED": "true", "DISCOVERY_SERVICE_TOKEN": TOKEN,
        "DISCOVERY_SYNTHETIC_ENABLED": "true", "APP_ENV": "local",
    }.items():
        monkeypatch.setenv(name, value)
    record = {"limiter": 0, "begin": 0, "find": 0, "runs": [], "fail": None, "limited": None, "attempt": 1}

    def limiter(*_args):
        record["limiter"] += 1
        if record["limited"]:
            raise errors.rate_limited(record["limited"])

    def begin(*_args):
        record["begin"] += 1
        if record["fail"]:
            raise record["fail"]
        return {**VIEW, "execution_id": "e", "attempt": record["attempt"]}, record["attempt"] is not None

    def find(*_args):
        record["find"] += 1
        return VIEW

    monkeypatch.setattr(routes, "_check_rate_limit", limiter)
    monkeypatch.setattr(routes.executions, "begin", begin)
    monkeypatch.setattr(routes.executions, "find", find)
    app.dependency_overrides[get_session] = lambda: MagicMock()
    app.dependency_overrides[routes.current_time] = lambda: at(10)
    app.dependency_overrides[routes.get_runner] = lambda: lambda *args: record["runs"].append(args[:2])
    yield record
    for dependency in (get_session, routes.current_time, routes.get_runner):
        app.dependency_overrides.pop(dependency, None)


def request(method, token=TOKEN, **kwargs):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    client = TestClient(app)
    if method == "GET":
        return client.get(f"{BASE}/e", headers=headers)
    return client.post(BASE, headers=headers, **({"json": BODY} | kwargs))


def nothing_happened(calls):
    return calls["begin"] == calls["find"] == 0 and calls["runs"] == []


def test_a_new_execution_is_scheduled_and_a_running_one_is_not(calls):
    assert request("POST").status_code == 202 and calls["runs"] == [("e", 1)]
    calls["attempt"] = None
    assert request("POST").status_code == 202 and len(calls["runs"]) == 1


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_refusals_before_the_limit_have_no_effect(calls, monkeypatch, method):
    assert (request(method, token=None).status_code, request(method, token="e" * 40).status_code) == (401, 403)
    monkeypatch.setenv("DISCOVERY_ENABLED", "false")
    disabled = request(method, token=None)
    assert (disabled.status_code, disabled.json()["code"]) == (503, "disabled")
    assert calls["limiter"] == 0 and nothing_happened(calls)


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_rate_limit_is_shared_and_informs_retry_after(calls, method):
    calls["limited"] = 12
    response = request(method)
    assert (response.status_code, response.headers["retry-after"]) == (429, "12")
    assert nothing_happened(calls)


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_synthetic_source_outside_the_demonstration_is_refused(calls, monkeypatch, method):
    monkeypatch.setenv("APP_ENV", "production")
    response = request(method)
    assert (response.status_code, response.json()["code"]) == (403, "synthetic_forbidden")
    assert nothing_happened(calls)


@pytest.mark.parametrize(("changes", "status", "code", "field"), [
    ({"json": {**BODY, "version": 2}}, 422, "unsupported_version", "version"),
    ({"json": {**BODY, "source": "real"}}, 422, "invalid_field", "source"),
    ({"json": {**BODY, "extra": 1}}, 422, "invalid_field", "extra"),
    ({"json": None, "content": "{"}, 400, "invalid_json", None),
    ({"json": None, "content": " " * 262145}, 413, "payload_too_large", None),
])
def test_invalid_bodies_follow_the_contract(calls, changes, status, code, field):
    response = request("POST", **changes)
    assert (response.status_code, response.json()["code"], response.json()["field"]) == (status, code, field)
    assert calls["limiter"] == 1 and nothing_happened(calls)


def test_storage_failure_is_a_safe_503(calls):
    calls["fail"] = OperationalError("select segredo", {}, Exception("host interno"))
    response = request("POST")
    assert (response.status_code, response.json()["code"]) == (503, "source_unavailable")
    assert "segredo" not in response.text and "interno" not in response.text


def test_correlation_logs_are_emitted_under_the_server_logging_configuration():
    # O Uvicorn não emite INFO de loggers fora da sua hierarquia, e o caplog esconderia isso.
    script = (
        "import logging.config, uvicorn.config\n"
        "logging.config.dictConfig(uvicorn.config.LOGGING_CONFIG)\n"
        "from app.discovery import executions, service\n"
        "executions.logger.info('execucao-visivel')\n"
        "service.logger.info('lote-visivel')\n"
    )
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, check=True, timeout=60)
    assert "execucao-visivel" in result.stderr and "lote-visivel" in result.stderr
