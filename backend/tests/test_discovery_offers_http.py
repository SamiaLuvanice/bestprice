"""Fronteira HTTP da consulta de ofertas (spec 0089): sessão, parâmetros e erros. Sem banco."""

import base64
import json
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.auth.routes import current_user
from app.db import get_session
from app.discovery import offer_routes, routes
from app.discovery.errors import DiscoveryError
from app.discovery.offer_cursor import decode_cursor, encode_cursor
from app.discovery.offer_schemas import ListQuery
from app.main import app
from tests.discovery_support import at, example

URL = "/api/discovery/v1/offers"


@pytest.fixture
def seen(monkeypatch):
    """Vitrine ligada, com sessão válida e a leitura trocada por um dublê que registra o pedido."""
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", "t" * 32)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "local")
    calls = []

    def list_offers(_session, query, source, now, _user_id):
        calls.append((query, source, now))
        return {"version": 1, "source": source, "items": [], "next_cursor": None, "empty_reason": "empty"}

    monkeypatch.setattr(offer_routes, "list_offers", list_offers)
    app.dependency_overrides[get_session] = lambda: MagicMock()
    app.dependency_overrides[current_user] = lambda: MagicMock()
    app.dependency_overrides[routes.current_time] = lambda: at(10)
    yield calls
    for dependency in (get_session, current_user, routes.current_time):
        app.dependency_overrides.pop(dependency, None)


@pytest.fixture
def client():
    return TestClient(app)


def assert_error(response, code, field=None):
    published = next(item for item in example("errors") if item["body"]["code"] == code)
    body = response.json()
    assert (response.status_code, body["code"], body["field"]) == (published["status"], code, field)
    assert set(body) == {"code", "field", "message"}
    assert response.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("path", ["", f"/{uuid4()}", "/qualquer", "?limit=999"])
def test_without_a_session_nothing_else_is_checked(client, seen, monkeypatch, path):
    app.dependency_overrides.pop(current_user)
    monkeypatch.setenv("DISCOVERY_ENABLED", "false")
    assert_error(client.get(URL + path), "unauthenticated")
    assert seen == []


@pytest.mark.parametrize("change", [
    {"DISCOVERY_ENABLED": "false"}, {"DISCOVERY_SYNTHETIC_ENABLED": "false"},
    {"APP_ENV": "stage"}, {"APP_ENV": "production"},
])
@pytest.mark.parametrize("path", ["", f"/{uuid4()}", "?limit=999", "/malformado"])
def test_without_a_released_source_the_showcase_is_disabled(client, seen, monkeypatch, change, path):
    for name, value in change.items():
        monkeypatch.setenv(name, value)
    assert_error(client.get(URL + path), "disabled")
    assert seen == []


def test_defaults_and_accepted_parameters(client, seen):
    assert client.get(URL).status_code == 200
    accepted = client.get(URL, params={
        "q": "  Fone ", "category": "Áudio", "min_price": "80.00", "max_price": "80.00", "sort": "opportunity", "limit": "50",
    })
    assert accepted.status_code == 200 and accepted.headers["cache-control"] == "private, no-store"
    default, custom = (query for query, _, _ in seen)
    assert (default.sort, default.limit, default.q, default.cursor) == ("recent", 20, None, None)
    assert (custom.q, custom.min_price, custom.limit) == ("Fone", Decimal("80.00"), 50)
    assert seen[0][1:] == ("synthetic", at(10))


@pytest.mark.parametrize(("name", "value"), [
    ("limit", "0"), ("limit", "51"), ("limit", "abc"), ("sort", "cheapest"),
    ("min_price", "80"), ("min_price", "0.00"), ("max_price", "-1.00"), ("max_price", "1e2"), ("max_price", "NaN"),
    ("q", ""), ("q", "   "), ("q", "a" * 201), ("q", "a\x00"), ("category", ""), ("category", "\x00"),
    ("source", "synthetic"), ("desconhecido", "sentinela"),
])
def test_invalid_parameter_names_the_field_without_echoing_the_value(client, seen, name, value):
    response = client.get(URL, params={name: value})
    assert_error(response, "invalid_field", name)
    assert "sentinela" not in response.text and seen == []


def test_inverted_price_range(client, seen):
    assert_error(client.get(URL, params={"min_price": "100.00", "max_price": "99.99"}), "invalid_range", "min_price")
    assert seen == []


@pytest.mark.parametrize("failure", [OperationalError("SELECT segredo", {}, Exception("host interno"))])
def test_storage_failure_is_source_unavailable(client, seen, monkeypatch, failure):
    monkeypatch.setattr(offer_routes, "list_offers", MagicMock(side_effect=failure))
    response = client.get(URL)
    assert_error(response, "source_unavailable")
    assert "segredo" not in response.text and "host" not in response.text


def test_storage_failure_while_checking_the_session_is_source_unavailable(client, seen):
    app.dependency_overrides.pop(current_user)
    broken = MagicMock()
    broken.scalar.side_effect = OperationalError("SELECT 1", {}, Exception("fora"))
    app.dependency_overrides[get_session] = lambda: broken
    client.cookies.set("bestprice_session", "qualquer")
    assert_error(client.get(URL), "source_unavailable")


KEYS = {
    "recent": (datetime(2027, 1, 15, 10, tzinfo=UTC), uuid4()),
    "price_asc": (Decimal("99.90"), uuid4()),
    "price_desc": (Decimal("99.90"), uuid4()),
    "opportunity": (1, Decimal("-20.00"), datetime(2027, 1, 15, 10, tzinfo=UTC), uuid4()),
}


def forged(document) -> str:
    return base64.urlsafe_b64encode(json.dumps(document).encode()).decode().rstrip("=")


def reopened(cursor: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))


@pytest.mark.parametrize("sort", KEYS)
def test_cursor_round_trip_ignores_the_page_size(sort):
    query = ListQuery(sort=sort, q="fone", limit=2)
    cursor = encode_cursor(query, "synthetic", KEYS[sort])
    assert decode_cursor(cursor, ListQuery(sort=sort, q="fone", limit=50), "synthetic") == KEYS[sort]


@pytest.mark.parametrize("change", [
    {"sort": "price_desc"}, {"q": "outra"}, {"category": "Áudio"}, {"min_price": "1.00"}, {"max_price": "9.00"},
])
def test_cursor_from_another_query_is_refused(change):
    cursor = encode_cursor(ListQuery(sort="price_asc"), "synthetic", KEYS["price_asc"])
    with pytest.raises(DiscoveryError) as error:
        decode_cursor(cursor, ListQuery(**{"sort": "price_asc", **change}), "synthetic")
    assert error.value.code == "invalid_cursor"


def test_cursor_from_another_source_is_refused():
    query = ListQuery()
    with pytest.raises(DiscoveryError):
        decode_cursor(encode_cursor(query, "outra", KEYS["recent"]), query, "synthetic")


@pytest.mark.parametrize("key", [
    [], ["2027-01-15T10:00:00+00:00"], ["2027-01-15T10:00:00", str(uuid4())], ["ontem", str(uuid4())],
    ["2027-01-15T10:00:00+00:00", "1"], [1, 2], None, "texto", ["0001-01-01T00:00:00+23:00", str(uuid4())],
])
def test_tampered_key_is_refused(key):
    query = ListQuery()
    document = {**reopened(encode_cursor(query, "synthetic", KEYS["recent"])), "key": key}
    with pytest.raises(DiscoveryError) as error:
        decode_cursor(forged(document), query, "synthetic")
    assert error.value.code == "invalid_cursor"


@pytest.mark.parametrize("price", ["NaN", "Infinity", "1e5", "٣.٠٠", "9" * 40 + ".00"])
def test_tampered_price_is_refused(price):
    query = ListQuery(sort="price_asc")
    document = {**reopened(encode_cursor(query, "synthetic", KEYS["price_asc"])), "key": [price, str(uuid4())]}
    with pytest.raises(DiscoveryError):
        decode_cursor(forged(document), query, "synthetic")


@pytest.mark.parametrize("cursor", ["", "%%%", "a", "ção", "A" * 2000, forged([]), forged({}), forged(1)])
def test_unreadable_cursor_over_http(client, seen, monkeypatch, cursor):
    def list_offers(_session, query, source, _now, _user_id):
        return decode_cursor(query.cursor, query, source)

    monkeypatch.setattr(offer_routes, "list_offers", list_offers)
    assert_error(client.get(URL, params={"cursor": cursor}), "invalid_cursor", "cursor")
