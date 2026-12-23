"""Lista e detalhe de ofertas por HTTP com sessão real e PostgreSQL (spec 0089)."""

import hashlib
import json
import random
import uuid
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select, text
from sqlalchemy.orm import Session

from app.auth.routes import get_clock
from app.db import get_session
from app.discovery import routes
from app.discovery.assessment import rank_opportunities
from app.discovery.models import (
    DiscoveryExecution,
    DiscoveryOffer,
    DiscoveryPriceObservation,
)
from app.discovery.service import assess_offers
from app.main import app
from app.products.models import User, UserSession
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    at,
    example,
    ingest,
    migrated_engine,
    seed_personal_data,
    snapshot,
)

URL = "/api/discovery/v1/offers"
PUBLISHED = Path(__file__).resolve().parents[2] / "specs/0089-api-lista-e-detalhe-de-ofertas/examples/v1"
CLOCK = {"now": at(10)}
SORTS = ("recent", "price_asc", "price_desc", "opportunity")


@pytest.fixture
def engine(monkeypatch):
    engine = migrated_engine(monkeypatch)
    seed_personal_data(engine)
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", "t" * 32)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "local")
    CLOCK["now"] = at(10, 30)

    def session():
        with Session(engine) as opened:
            yield opened

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[routes.current_time] = lambda: CLOCK["now"]
    app.dependency_overrides[get_clock] = lambda: lambda: CLOCK["now"]
    yield engine
    for dependency in (get_session, routes.current_time, get_clock):
        app.dependency_overrides.pop(dependency, None)
    engine.dispose()


@pytest.fixture
def client(engine):
    token = uuid.uuid4().hex
    with Session(engine) as session:
        user = User(email=f"{uuid.uuid4()}@example.com", password_hash="teste")
        session.add(user)
        session.flush()
        # Um dia inteiro pela frente: nenhuma consulta do teste renova a sessão.
        session.add(UserSession(
            user_id=user.id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=at(10) + timedelta(hours=24), absolute_expires_at=at(10) + timedelta(days=7),
        ))
        session.commit()
    client = TestClient(app)
    client.cookies.set("bestprice_session", token)
    return client


@pytest.fixture
def scenario(engine):
    """Cenário da 0084 às 10h30. IDs crescentes de A a D reproduzem os desempates publicados."""
    def fixed_id(_offer, _args, kwargs):
        kwargs["id"] = uuid.UUID(int="ABCD".index(kwargs["external_id"]) + 1)

    event.listen(DiscoveryOffer, "init", fixed_id)
    try:
        ingest(engine, example("batch-1"), at(10))
        ingest(engine, example("batch-2"), at(10, 30))
    finally:
        event.remove(DiscoveryOffer, "init", fixed_id)
    return engine


def letters(body) -> str:
    return "".join("ABCD"[uuid.UUID(item["id"]).int - 1] for item in body["items"])


def get(client, **params):
    response = client.get(URL, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def published(name: str) -> dict:
    return json.loads((PUBLISHED / f"{name}.json").read_text(encoding="utf-8"))


def walk(client, limit: int, **params) -> list[str]:
    found, cursor = [], None
    while True:
        body = get(client, limit=limit, **params, **({"cursor": cursor} if cursor else {}))
        assert len(body["items"]) <= limit and body["version"] == 1
        found += [item["id"] for item in body["items"]]
        cursor = body["next_cursor"]
        if cursor is None:
            return found
        assert len(body["items"]) == limit


def make_offer(session, number: int, prices, **facts) -> DiscoveryOffer:
    """Oferta com a série `prices` (um preço por segundo). O último é o atual."""
    start = facts.pop("start", at(9))
    values = {
        "source": "synthetic", "listing_id": f"MLB{number}", "seller_id": "loja", "variant": "standard",
        "external_id": f"e{number}", "campaign_id": "c", "catalog_id": None, "title": f"Oferta {number}",
        "category": "Áudio", "image_url": None, "destination": f"https://ofertas.invalid/{number}",
        "currency": "BRL", "price": prices[-1], "reference_price": None, "shipping": "excluded",
        "condition": "none", "available": True, "evidence": "third_party", "expires_at": at(12),
        "first_observed_at": start, "last_observed_at": start + timedelta(seconds=len(prices)), **facts,
    }
    offer = DiscoveryOffer(**values)
    session.add(offer)
    session.flush()
    previous = None
    for index, price in enumerate(prices):
        if price != previous:
            session.add(DiscoveryPriceObservation(
                offer_id=offer.id, price=price, observed_at=start + timedelta(seconds=index),
                reason="changed" if previous else "first",
            ))
        previous = price
    return offer


def populate(engine, size: int, seed: int = 7, points: int = 6) -> None:
    """Poucos preços e instantes distintos, para forçar empates em todas as ordens."""
    chance = random.Random(seed)
    options = [Decimal(value) for value in ("0.01", "79.99", "80.00", "100.00", "199.99", "200.00", "3000.00")]
    with Session(engine) as session:
        for number in range(1, size + 1):
            make_offer(
                session, number, [chance.choice(options) for _ in range(chance.randint(1, points))],
                start=at(9, chance.randint(0, 2)), condition=chance.choice(["none", "none", "none", "coupon"]),
            )
        session.commit()


# --- Contrato publicado -------------------------------------------------------------------------

def test_list_and_detail_match_the_published_examples(client, scenario):
    assert get(client) == published("list")
    detail = client.get(f"{URL}/{uuid.UUID(int=1)}")
    assert (detail.status_code, detail.json()) == (200, published("detail"))


def test_published_examples_only_add_to_the_0084_contract():
    names = {uuid.UUID(int=number): letter for number, letter in enumerate("ABCD", start=1)}
    items = published("list")["items"]
    reduced = [{**{k: v for k, v in i.items() if k != "assessment"}, "id": names[uuid.UUID(i["id"])]} for i in items]
    assert reduced == example("list")["items"]
    assert published("errors") == [
        item for item in example("errors") if item["body"]["code"] in {
            "unauthenticated", "not_found", "expired", "invalid_cursor", "invalid_range", "disabled", "source_unavailable",
        }
    ] + [{"status": 422, "body": {"code": "invalid_field", "field": "limit", "message": "Valor inválido ou ausente."}}]


def test_detail_repeats_the_list_item(client, scenario):
    items = get(client)["items"]
    assert len(items) == 4
    for item in items:
        detail = client.get(f"{URL}/{item['id']}").json()
        history = detail.pop("price_history")
        assert detail == item
        assert (history is None) == (item["assessment"]["coverage"] is None)


def test_response_has_no_internal_identifiers(client, scenario):
    body = client.get(URL).text + client.get(f"{URL}/{uuid.UUID(int=1)}").text
    for private in ("external_id", "campaign", "run_id", "last_run", "lote-", "email"):
        assert private not in body


# --- Sessão ----------------------------------------------------------------------------------------

def test_expired_or_unknown_session_is_401(client, scenario):
    CLOCK["now"] = at(10) + timedelta(hours=24)
    for path in (URL, f"{URL}/{uuid.UUID(int=1)}"):
        assert (client.get(path).status_code, client.get(path).json()["code"]) == (401, "unauthenticated")
    stranger = TestClient(app)
    stranger.cookies.set("bestprice_session", "desconhecida")
    assert stranger.get(URL).status_code == 401


def test_session_renewal_reaches_the_browser_even_on_errors(client, scenario):
    CLOCK["now"] = at(10) + timedelta(minutes=90)
    response = client.get(URL, params={"limit": 51})
    assert response.status_code == 422 and response.headers["cache-control"] == "private, no-store"
    assert "bestprice_session=" in response.headers["set-cookie"]


# --- Ordem, filtros e páginas ----------------------------------------------------------------------

def test_reference_orders_and_filters(client, scenario):
    assert letters(get(client)) == "ACBD"
    assert letters(get(client, sort="price_asc")) == "ABC"
    assert letters(get(client, sort="price_desc")) == "BCA"
    assert letters(get(client, sort="opportunity")) == "A"
    assert letters(get(client, category="Áudio", q="caixa")) == "D"
    assert letters(get(client, min_price="80.00")) == "ACB"
    assert letters(get(client, min_price="80.01", max_price="99.90")) == "CB"
    assert letters(get(client, max_price="80.00")) == "A"


def test_contract_example_of_a_cursor_page(client, scenario):
    first = get(client, sort="price_asc", limit=2)
    assert letters(first) == "AB" and first["next_cursor"]
    last = get(client, sort="price_asc", limit=2, cursor=first["next_cursor"])
    assert letters(last) == "C" and last["next_cursor"] is None and last["empty_reason"] is None


@pytest.mark.parametrize("sort", SORTS)
def test_every_page_size_visits_each_offer_once_in_the_same_order(engine, client, sort):
    populate(engine, 60)
    whole = walk(client, 50, sort=sort)
    assert len(whole) == len(set(whole)) > 10
    for limit in (1, 7, 20):
        assert walk(client, limit, sort=sort) == whole
    with Session(engine) as session:
        offers = list(session.scalars(select(DiscoveryOffer)))
    free = [offer for offer in offers if offer.condition == "none"]
    expected = {
        "recent": sorted(offers, key=lambda o: (-o.last_observed_at.timestamp(), o.id)),
        "price_asc": sorted(free, key=lambda o: (o.price, o.id)),
        "price_desc": sorted(free, key=lambda o: (-o.price, o.id)),
    }
    if sort in expected:
        assert whole == [str(offer.id) for offer in expected[sort]]


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_opportunities_follow_the_order_of_the_assessment(engine, client, seed):
    populate(engine, 120, seed)
    with Session(engine) as session:
        chance = random.Random(seed)
        # Preços quaisquer exercitam o arredondamento do percentual nos dois lados.
        for number in range(1000, 1150):
            make_offer(session, number, [Decimal(chance.randint(1, 20000)) / 100 for _ in range(3)])
        # Meio centésimo exato: 200,00 para 199,99 é 0,005%.
        make_offer(session, 2000, [Decimal("200.00"), Decimal("199.99")])
        # A série não termina no preço da oferta: não é confiável e não pode ocupar posição.
        make_offer(session, 2001, [Decimal("500.00"), Decimal("400.00")], price=Decimal("300.00"))
        # Contextos que a avaliação considera ambíguos.
        make_offer(session, 2002, [Decimal("500.00"), Decimal("400.00")], available=False)
        make_offer(session, 2003, [Decimal("500.00"), Decimal("400.00")], shipping="unknown")
        make_offer(session, 2004, [Decimal("500.00"), Decimal("400.00")], catalog_id="MLB2004")
        # Observação posterior à oferta lida não entra na conta.
        late = make_offer(session, 2005, [Decimal("500.00"), Decimal("400.00")])
        session.add(DiscoveryPriceObservation(
            offer_id=late.id, price=Decimal("1.00"), observed_at=at(9, 30), reason="changed",
        ))
        session.commit()
        offers = list(session.scalars(select(DiscoveryOffer)))
        ranked = rank_opportunities(assess_offers(session, offers, at(10, 30)))
    assert len(ranked) > 50
    assert walk(client, 7, sort="opportunity") == [str(item.offer_id) for item in ranked]


def test_search_ignores_case_and_treats_wildcards_as_text(engine, client):
    with Session(engine) as session:
        for number, title in enumerate(("Caixa de som portátil", "Fone 100% algodão", "Fone 100 algodão", "a_b", "acb"), 1):
            make_offer(session, number, [Decimal("10.00")], title=title)
        session.commit()

    def titles(q):
        return sorted(item["title"] for item in get(client, q=q)["items"])

    assert titles("PORTÁTIL") == ["Caixa de som portátil"]
    assert titles("100%") == ["Fone 100% algodão"]
    assert titles("a_b") == ["a_b"]
    assert titles("\\") == []


def test_cursor_of_another_query_is_refused_over_http(client, scenario):
    cursor = get(client, limit=1)["next_cursor"]
    for change in ({"sort": "price_asc"}, {"q": "fone"}):
        response = client.get(URL, params={"cursor": cursor, **change})
        assert (response.status_code, response.json()["code"]) == (422, "invalid_cursor")


# --- Validade, ausência e falha da fonte -----------------------------------------------------------

def test_offer_expiring_between_list_and_detail(client, scenario):
    CLOCK["now"] = at(11) - timedelta(seconds=1)
    assert letters(get(client)) == "ACBD"
    assert client.get(f"{URL}/{uuid.UUID(int=2)}").status_code == 200
    CLOCK["now"] = at(11)
    assert letters(get(client)) == "ACD"
    gone = client.get(f"{URL}/{uuid.UUID(int=2)}")
    assert (gone.status_code, gone.json()) == (410, {"code": "expired", "field": None, "message": "Esta oferta já expirou."})


@pytest.mark.parametrize("identifier", [
    str(uuid.uuid4()), "A", "1", "%00", uuid.UUID(int=1).hex, f"{{{uuid.UUID(int=1)}}}", f"urn:uuid:{uuid.UUID(int=1)}",
])
def test_unknown_offer_is_404(client, scenario, identifier):
    response = client.get(f"{URL}/{identifier}")
    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def execution(engine, status: str, hour: int = 9, lease: timedelta = timedelta(minutes=1)) -> None:
    with Session(engine) as session:
        session.add(DiscoveryExecution(
            source="synthetic", window_start=at(hour), execution_id=f"synthetic-{hour}", status=status, attempt=1,
            started_at=at(hour), lease_expires_at=CLOCK["now"] + lease, batches_total=1, batches=[],
        ))
        session.commit()


def test_empty_and_no_match_are_different(client, scenario):
    assert get(client)["empty_reason"] is None
    assert get(client, q="inexistente")["empty_reason"] == "no_match"
    assert get(client, category="áudio")["empty_reason"] == "no_match"  # igualdade exata
    CLOCK["now"] = at(12)
    body = get(client, q="fone")
    assert (body["items"], body["empty_reason"], body["next_cursor"]) == ([], "empty", None)


def test_page_that_empties_while_browsing_has_no_reason(client, scenario):
    cursor = get(client, limit=2)["next_cursor"]
    CLOCK["now"] = at(12)
    assert get(client, limit=2, cursor=cursor)["empty_reason"] is None


@pytest.mark.parametrize(("status", "lease", "expected"), [
    ("failed", 1, 503), ("running", -1, 503), ("running", 1, 200), ("succeeded", 1, 200), ("partial", 1, 200),
])
def test_source_failure_is_not_an_empty_showcase(engine, client, status, lease, expected):
    execution(engine, "succeeded" if status == "failed" else "failed", hour=8)
    execution(engine, status, lease=timedelta(minutes=lease))
    response = client.get(URL)
    assert response.status_code == expected
    assert (response.json().get("code") or response.json()["empty_reason"]) == (
        "source_unavailable" if expected == 503 else "empty"
    )


def test_source_failure_keeps_showing_offers_still_valid(engine, client, scenario):
    execution(engine, "failed")
    assert letters(get(client)) == "ACBD"
    assert get(client, q="inexistente")["empty_reason"] == "no_match"


@pytest.mark.parametrize("environment", ["stage", "production"])
def test_stored_fictional_data_never_appears_in_a_deployed_environment(client, scenario, monkeypatch, environment):
    monkeypatch.setenv("APP_ENV", environment)
    for path in (URL, f"{URL}/{uuid.UUID(int=1)}"):
        response = client.get(path)
        assert (response.status_code, response.json()["code"]) == (503, "disabled")


def test_offer_from_another_source_is_invisible(engine, client, scenario):
    with engine.begin() as connection:
        connection.execute(text("UPDATE discovery_offers SET source = 'outra' WHERE external_id = 'A'"))
    assert letters(get(client)) == "CBD"
    assert client.get(f"{URL}/{uuid.UUID(int=1)}").status_code == 404


# --- Direitos, histórico e leitura limitada --------------------------------------------------------

def test_source_without_history_rights_exposes_only_its_own_facts(client, scenario, monkeypatch):
    monkeypatch.setattr("app.discovery.assessment.HISTORY_SOURCES", frozenset())
    detail = client.get(f"{URL}/{uuid.UUID(int=1)}").json()
    assert (detail["price"], detail["reference_price"], detail["comparable_price"]) == ("80.00", "150.00", "80.00")
    assert detail["previous_price"] is None and detail["price_history"] is None
    assessment = detail["assessment"]
    assert assessment.pop("reasons") == ["history_not_allowed"] and assessment.pop("explanation")
    assert set(assessment.values()) == {None}
    body = get(client, sort="opportunity")
    assert (body["items"], body["empty_reason"]) == ([], "no_match")


def test_history_is_limited_to_the_latest_points(engine, client):
    with Session(engine) as session:
        offer_id = make_offer(session, 1, [Decimal(100 + n % 2) for n in range(130)]).id
        session.commit()
    detail = client.get(f"{URL}/{offer_id}").json()
    history = detail["price_history"]
    assert len(history) == 100 and history == sorted(history, key=lambda point: point["observed_at"])
    assert history[-1] == {"observed_at": "2027-01-15T09:02:09Z", "price": "101.00"}
    assert detail["assessment"]["coverage"]["starts_at"] == "2027-01-15T09:00:00Z"


def test_reading_writes_nothing(engine, client, scenario):
    tables = (*DISCOVERY_TABLES, *PERSONAL_TABLES)
    before = snapshot(engine, tables)
    for sort in SORTS:
        get(client, sort=sort)
    get(client, q="inexistente")
    client.get(f"{URL}/{uuid.UUID(int=1)}")
    assert snapshot(engine, tables) == before


@contextmanager
def statements(engine):
    found: list[str] = []

    def record(_connection, _cursor, statement, *_rest):
        found.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield found
    finally:
        event.remove(engine, "before_cursor_execute", record)


def test_number_of_queries_does_not_depend_on_volume_or_page_size(engine, client):
    def measure():
        counts = {}
        for sort in SORTS:
            for limit in (1, 50):
                with statements(engine) as found:
                    assert get(client, sort=sort, limit=limit)["items"]
                counts[sort, limit] = len(found)
        return counts

    populate(engine, 30)
    small = measure()
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE discovery_offers CASCADE"))
    populate(engine, 600, seed=8)
    assert measure() == small
    assert set(small.values()) == {4}  # sessão, usuário, página e séries
