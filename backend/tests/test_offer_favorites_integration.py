"""Favoritos privados por HTTP com sessões reais e PostgreSQL (spec 0091)."""

import base64
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.discovery.repository import purge_expired_discovery
from app.main import app
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    at,
    example,
    ingest,
    load_scenario,
    make_offer,
    open_showcase,
    rows,
    sign_in,
    snapshot,
    statements,
)

OFFERS = "/api/discovery/v1/offers"
FAVORITES = "/api/discovery/v1/favorites"
SPECS = Path(__file__).resolve().parents[2] / "specs"
CLOCK = {"now": at(10, 30)}
A, B, C, D = (uuid.UUID(int=number) for number in range(1, 5))
UNKNOWN = uuid.UUID(int=5)


@pytest.fixture
def engine(monkeypatch):
    CLOCK["now"] = at(10, 30)
    yield from open_showcase(monkeypatch, CLOCK)


@pytest.fixture
def scenario(engine):
    load_scenario(engine)
    return engine


@pytest.fixture
def account(engine):
    return sign_in(engine)


@pytest.fixture
def client(account):
    return account[0]


def published(name: str, spec: str = "0091-favoritos-privados-de-ofertas") -> dict:
    return json.loads((SPECS / spec / f"examples/v1/{name}.json").read_text(encoding="utf-8"))


def save(client, offer_id, status: int = 204):
    response = client.put(f"{FAVORITES}/{offer_id}")
    assert response.status_code == status, response.text
    return response


def remove(client, offer_id, status: int = 204):
    response = client.delete(f"{FAVORITES}/{offer_id}")
    assert response.status_code == status, response.text
    return response


def favorites(client, **params) -> dict:
    response = client.get(FAVORITES, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def saved_ids(client) -> list[str]:
    return [item["offer_id"] for item in favorites(client)["items"]]


def stored(engine, user_id) -> list[tuple]:
    return rows(engine, "SELECT offer_id, saved_at FROM offer_favorites WHERE user_id = :user ORDER BY offer_id", user=user_id)


def marks(client) -> dict[str, bool]:
    return {item["id"]: item["favorite"] for item in client.get(OFFERS).json()["items"]}


def insert_reference(engine, user_id, offer_id, saved_at) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO offer_favorites (user_id, offer_id, saved_at) VALUES (:user, :offer, :at)"),
            {"user": user_id, "offer": offer_id, "at": saved_at},
        )


# --- Contrato e estado -----------------------------------------------------------------------------

def test_list_and_detail_match_the_published_examples_and_only_add_the_mark(client, scenario):
    save(client, A)
    assert client.get(OFFERS).json() == published("list")
    assert client.get(f"{OFFERS}/{A}").json() == published("detail")
    before = "0089-api-lista-e-detalhe-de-ofertas"
    page, detail = published("list"), published("detail")
    for offer in (*page["items"], detail):
        assert isinstance(offer.pop("favorite"), bool)
    assert (page, detail) == (published("list", before), published("detail", before))


def test_favorites_match_the_published_example(account, engine, scenario):
    client, user_id = account
    save(client, A)
    CLOCK["now"] = at(10, 31)
    save(client, B)
    insert_reference(engine, user_id, UNKNOWN, at(10, 32))
    CLOCK["now"] = at(11)
    assert favorites(client) == published("favorites")


def test_saving_and_removing_show_everywhere(client, scenario):
    assert set(marks(client).values()) == {False} and favorites(client) == {"version": 1, "items": [], "next_cursor": None}
    response = save(client, C)
    assert response.content == b"" and response.headers["cache-control"] == "private, no-store"
    assert [key for key, value in marks(client).items() if value] == [str(C)]
    assert client.get(f"{OFFERS}/{C}").json()["favorite"] is True
    assert client.get(f"{OFFERS}/{A}").json()["favorite"] is False
    assert saved_ids(client) == [str(C)]
    remove(client, C)
    assert set(marks(client).values()) == {False} and saved_ids(client) == []
    assert client.get(f"{OFFERS}/{C}").json()["favorite"] is False


def test_repeating_keeps_one_favorite_with_the_first_date(account, engine, scenario):
    client, user_id = account
    save(client, A)
    CLOCK["now"] = at(10, 45)
    save(client, A)
    assert stored(engine, user_id) == [(A, at(10, 30))]
    remove(client, A)
    remove(client, A)
    assert stored(engine, user_id) == []


def at_once(count: int, action) -> list[int]:
    barrier = Barrier(count)

    def run(index: int) -> int:
        barrier.wait()
        return action(index).status_code

    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(run, range(count)))


def twin(client) -> TestClient:
    """Outra aba da mesma pessoa: cliente próprio, mesma sessão."""
    other = TestClient(app)
    other.cookies.set("bestprice_session", client.cookies["bestprice_session"])
    return other


def test_simultaneous_requests_leave_a_single_favorite(account, engine, scenario):
    client, user_id = account
    tabs = [twin(client) for _ in range(12)]
    assert set(at_once(12, lambda index: tabs[index].put(f"{FAVORITES}/{A}"))) == {204}
    assert [offer_id for offer_id, _ in stored(engine, user_id)] == [A]
    mixed = at_once(12, lambda index: tabs[index].request("PUT" if index % 2 else "DELETE", f"{FAVORITES}/{A}"))
    assert set(mixed) == {204}
    assert len(stored(engine, user_id)) <= 1


def test_same_listing_from_another_seller_is_another_offer_and_a_new_campaign_is_not(client, engine, scenario):
    save(client, A)
    assert [key for key, value in marks(client).items() if value] == [str(A)]
    renewed = example("batch-2")
    renewed["run_id"] = "lote-campanha-nova"
    renewed["items"] = [
        {**item, "campaign_id": "campanha-nova", "external_id": "outro", "observed_at": "2027-01-15T10:40:00Z"}
        for item in renewed["items"] if item["external_id"] == "A"
    ]
    assert len(renewed["items"]) == 1
    CLOCK["now"] = at(10, 40)
    ingest(engine, renewed, at(10, 40))
    assert rows(engine, "SELECT campaign_id FROM discovery_offers WHERE id = :id", id=A) == [("campanha-nova",)]
    assert [(item["offer_id"], item["status"]) for item in favorites(client)["items"]] == [(str(A), "active")]


# --- Isolamento -------------------------------------------------------------------------------------

def test_another_account_cannot_see_change_or_remove_it(account, engine, scenario):
    owner, owner_id = account
    other, other_id = sign_in(engine)
    save(owner, A)
    before = stored(engine, owner_id)
    assert set(marks(other).values()) == {False} and saved_ids(other) == []
    assert other.get(f"{OFFERS}/{A}").json()["favorite"] is False
    known, unknown = remove(other, A), remove(other, UNKNOWN)
    assert (known.content, known.headers) == (unknown.content, unknown.headers)
    assert stored(engine, owner_id) == before
    CLOCK["now"] = at(10, 50)
    save(other, A)
    assert stored(engine, owner_id) == before and stored(engine, other_id) == [(A, at(10, 50))]
    remove(other, A)
    assert saved_ids(owner) == [str(A)]


def test_a_cursor_from_another_account_only_reads_its_own_favorites(account, engine, scenario):
    owner, _ = account
    other, _ = sign_in(engine)
    for offer_id in (A, B, C):
        save(owner, offer_id)
    save(other, D)
    cursor = favorites(owner, limit=1)["next_cursor"]
    assert [item["offer_id"] for item in favorites(other, cursor=cursor)["items"]] in ([], [str(D)])


def test_without_a_valid_session_everything_is_401(account, engine, scenario):
    client, user_id = account
    save(client, A)
    CLOCK["now"] = at(10) + timedelta(hours=24)
    for visitor in (client, TestClient(app)):
        for method, path in (("GET", FAVORITES), ("PUT", f"{FAVORITES}/{A}"), ("DELETE", f"{FAVORITES}/{A}"), ("PUT", f"{FAVORITES}/x")):
            response = visitor.request(method, path)
            assert (response.status_code, response.json()["code"]) == (401, "unauthenticated")
    assert len(stored(engine, user_id)) == 1


# --- Páginas ----------------------------------------------------------------------------------------

def test_pages_visit_every_favorite_once_from_the_newest(account, engine):
    client, user_id = account
    with Session(engine) as session:
        offers = [make_offer(session, number, [Decimal("10.00")]).id for number in range(1, 24)]
        session.commit()
    # Três favoritos por instante, para forçar empates na fronteira das páginas. Um microssegundo entre os
    # instantes: um cursor que arredondasse a data pularia ou repetiria favoritos.
    dates = {offer_id: at(10) + timedelta(microseconds=index // 3) for index, offer_id in enumerate(offers)}
    for offer_id, moment in dates.items():
        insert_reference(engine, user_id, offer_id, moment)
    expected = [str(key) for key in sorted(dates, key=lambda key: (-dates[key].timestamp(), key))]
    for limit in (1, 4, 20, 50):
        found, cursor = [], None
        while True:
            body = favorites(client, limit=limit, **({"cursor": cursor} if cursor else {}))
            found += [item["offer_id"] for item in body["items"]]
            cursor = body["next_cursor"]
            if cursor is None:
                break
            assert len(body["items"]) == limit
        assert found == expected


def forged_cursor(moment: str) -> str:
    return base64.urlsafe_b64encode(f"{moment}|{A}".encode()).decode().rstrip("=")


@pytest.mark.parametrize(("params", "code", "field"), [
    ({"limit": 0}, "invalid_field", "limit"), ({"limit": 51}, "invalid_field", "limit"),
    ({"sort": "recent"}, "invalid_field", "sort"), ({"user_id": str(A)}, "invalid_field", "user_id"),
    ({"cursor": ""}, "invalid_cursor", "cursor"), ({"cursor": "%%%"}, "invalid_cursor", "cursor"),
    ({"cursor": "a" * 2000}, "invalid_cursor", "cursor"), ({"cursor": "MjAyNw"}, "invalid_cursor", "cursor"),
    # Datas válidas que não cabem em UTC.
    ({"cursor": forged_cursor("0001-01-01T00:00:00+14:00")}, "invalid_cursor", "cursor"),
    ({"cursor": forged_cursor("9999-12-31T23:59:59-10:00")}, "invalid_cursor", "cursor"),
])
def test_invalid_parameters(client, params, code, field):
    response = client.get(FAVORITES, params=params)
    assert (response.status_code, response.json()["code"], response.json()["field"]) == (422, code, field)
    assert response.headers["cache-control"] == "private, no-store"


# --- Validade, retenção e revogação ----------------------------------------------------------------

PRIVATE_WHEN_EXPIRED = ("price", "destination", "assessment", "99.90", "150.00", "ofertas.invalid/b", "observed_at")


def test_saved_offer_expires_without_a_price_and_comes_back_when_renewed(client, engine, scenario):
    save(client, B)
    CLOCK["now"] = at(11) - timedelta(seconds=1)
    assert favorites(client)["items"][0]["status"] == "active"
    CLOCK["now"] = at(11)
    response = client.get(FAVORITES)
    item = response.json()["items"][0]
    assert (item["status"], item["offer"]["title"], item["offer"]["expires_at"]) == ("expired", "Fone preto", "2027-01-15T11:00:00Z")
    for forbidden in PRIVATE_WHEN_EXPIRED:
        assert forbidden not in response.text
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_offers SET expires_at = :end WHERE id = :id"), {"end": at(12), "id": B})
    assert favorites(client)["items"][0]["status"] == "active"


def test_only_an_offer_in_force_can_be_saved(account, engine, scenario):
    client, user_id = account
    CLOCK["now"] = at(11)
    assert save(client, B, 410).json()["code"] == "expired"
    for identifier in (UNKNOWN, "A", "1", A.hex, f"urn:uuid:{A}"):
        assert save(client, identifier, 404).json()["code"] == "not_found"
    assert remove(client, "A", 404).json()["code"] == "not_found"
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_offers SET source = 'outra' WHERE id = :id"), {"id": A})
    save(client, A, 404)
    assert stored(engine, user_id) == []


def assert_only_references(client, *offer_ids) -> None:
    response = client.get(FAVORITES)
    items = response.json()["items"]
    assert {item["offer_id"] for item in items} == {str(offer_id) for offer_id in offer_ids}
    assert {(item["status"], item["offer"]) for item in items} == {("unavailable", None)}
    for forbidden in ("Fone", "loja", "ofertas.invalid", "80.00", "synthetic", "udio"):
        assert forbidden not in response.text


def test_purged_offer_leaves_a_reference_that_can_be_removed(account, engine, scenario):
    client, user_id = account
    save(client, A)
    before = snapshot(engine, ("offer_favorites",))
    with Session(engine) as session:
        assert purge_expired_discovery(session, at(12) + timedelta(days=7), timedelta(days=7))[0] == 4
        session.commit()
    assert snapshot(engine, ("offer_favorites",)) == before
    assert_only_references(client, A)
    remove(client, A)
    assert stored(engine, user_id) == []


@pytest.mark.parametrize("change", [
    {"DISCOVERY_ENABLED": "false"}, {"DISCOVERY_SYNTHETIC_ENABLED": "false"}, {"APP_ENV": "stage"}, {"APP_ENV": "production"},
])
def test_revoked_source_hides_the_data_and_still_allows_cleaning(account, engine, scenario, monkeypatch, change):
    client, user_id = account
    save(client, A)
    save(client, D)
    for name, value in change.items():
        monkeypatch.setenv(name, value)
    assert_only_references(client, A, D)
    for identifier in (B, "A"):  # desligada vem antes de identificador malformado
        assert save(client, identifier, 503).json()["code"] == "disabled"
    remove(client, A)
    assert [offer_id for offer_id, _ in stored(engine, user_id)] == [D]


def test_favorite_of_another_source_is_only_a_reference(client, engine, scenario):
    save(client, A)
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_offers SET source = 'outra' WHERE id = :id"), {"id": A})
    assert_only_references(client, A)


# --- Nada além do favorito --------------------------------------------------------------------------

def test_nothing_else_is_written(client, engine, scenario):
    tables = (*DISCOVERY_TABLES, *PERSONAL_TABLES)
    before = snapshot(engine, tables)
    assert before["tracked_products"][0] >= 1 and before["price_alerts"][0] >= 1
    save(client, A)
    save(client, A)
    favorites(client)
    remove(client, A)
    save(client, UNKNOWN, 404)
    assert snapshot(engine, tables) == before


def test_number_of_queries_does_not_depend_on_the_page_size(account, engine):
    client, user_id = account
    with Session(engine) as session:
        offers = [make_offer(session, number, [Decimal("10.00"), Decimal("9.00")]).id for number in range(1, 61)]
        session.commit()
    for index, offer_id in enumerate(offers):
        insert_reference(engine, user_id, offer_id, at(10, 0, index))
    counts = {}
    for path in (OFFERS, FAVORITES):
        for limit in (1, 50):
            with statements(engine) as found:
                assert len(client.get(path, params={"limit": limit}).json()["items"]) == limit
            counts[path, limit] = len(found)
    # Sessão, usuário, página e séries; a lista de ofertas acrescenta as marcas da página.
    assert counts == {(OFFERS, 1): 5, (OFFERS, 50): 5, (FAVORITES, 1): 4, (FAVORITES, 50): 4}


def test_storage_failure_is_source_unavailable(client, engine, scenario):
    save(client, A)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE offer_favorites RENAME TO offer_favorites_gone"))
    try:
        for method, path in (("GET", FAVORITES), ("PUT", f"{FAVORITES}/{A}"), ("DELETE", f"{FAVORITES}/{A}")):
            response = client.request(method, path)
            assert (response.status_code, response.json()["code"]) == (503, "source_unavailable")
            assert "offer_favorites" not in response.text
    finally:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE offer_favorites_gone RENAME TO offer_favorites"))
    assert saved_ids(client) == [str(A)]
