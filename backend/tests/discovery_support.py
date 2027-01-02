"""Apoio dos testes de integração da descoberta de ofertas (specs 0086 a 0091). Não é um módulo de teste."""

import hashlib
import json
import os
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.auth.models import User, UserSession
from app.auth.routes import get_clock
from app.db import get_session
from app.discovery import routes, service
from app.discovery.models import DiscoveryOffer, DiscoveryPriceObservation
from app.discovery.routes import parse_batch
from app.main import app
from app.products.models import (
    Notification,
    PriceAlert,
    PriceHistory,
    Product,
    ProductEvent,
    TrackedProduct,
)

EXAMPLES = Path(__file__).resolve().parents[2] / "specs/0084-contrato-ofertas-lotes-sinteticos/examples/v1"
DISCOVERY_TABLES = (
    "discovery_runs", "discovery_offers", "discovery_price_observations",
    "discovery_run_items", "discovery_executions", "discovery_request_attempts",
)
PERSONAL_TABLES = (
    "users", "products", "tracked_products", "price_history", "price_alerts", "notifications",
    "product_events", "user_sessions",
)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}


def example(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def at(hour: int, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2027, 1, 15, hour, minute, second, tzinfo=UTC)


def database_url_for_tests() -> str:
    """URL do banco isolado. Os testes esvaziam as tabelas da descoberta, então só rodam em banco local de teste."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL não configurada para integração PostgreSQL")
    parsed = make_url(url)
    if parsed.host not in LOCAL_HOSTS or "test" not in (parsed.database or "").lower():
        pytest.fail("TEST_DATABASE_URL deve apontar para um banco local cujo nome contém 'test'")
    return url


def migrated_engine(monkeypatch: pytest.MonkeyPatch):
    url = database_url_for_tests()
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE " + ", ".join(DISCOVERY_TABLES) + " CASCADE"))
    return engine


def ingest(engine, document: dict, now: datetime) -> dict:
    """Mesmo caminho da rota depois da autorização: validar, calcular o hash e receber."""
    batch, parsed = parse_batch(json.dumps(document).encode())
    with Session(engine) as session:
        return service.receive_batch(session, batch, service.content_hash(parsed), now)


def snapshot(engine, tables) -> dict[str, tuple]:
    """Contagem e hash do conteúdo de cada tabela, para provar que nada mudou."""
    result = {}
    with engine.connect() as connection:
        for table in tables:
            row = connection.execute(text(
                f"SELECT count(*), md5(coalesce(string_agg(t::text, ',' ORDER BY t::text), '')) FROM {table} t",
            )).one()
            result[table] = tuple(row)
    return result


def seed_personal_data(engine) -> None:
    """Um acompanhamento completo com alerta, que a ingestão jamais pode tocar."""
    now = datetime(2027, 1, 1, 12, tzinfo=UTC)
    with Session(engine) as session:
        user = User(email=f"{uuid.uuid4()}@example.com", password_hash="teste")
        product = Product(
            external_id=f"MLB{uuid.uuid4().int % 10**15}", title="Fone", canonical_url=f"https://x/{uuid.uuid4()}",
            current_price=Decimal("80.00"), currency="BRL", price_context="mlb_marketplace_unit",
            availability="available", lookup_status="located", last_attempt_status="ok",
            last_attempt_at=now, last_success_at=now, last_price_observed_at=now,
        )
        session.add_all([user, product])
        session.flush()
        tracked = TrackedProduct(user_id=user.id, product_id=product.id, active=True, active_since=now)
        session.add(tracked)
        session.flush()
        alert = PriceAlert(tracked_product_id=tracked.id, target_price=Decimal("90.00"))
        session.add_all([
            alert,
            PriceHistory(product_id=product.id, price=Decimal("80.00"), currency="BRL", captured_at=now),
            ProductEvent(
                product_id=product.id, type="price_drop", previous_value="100.00", current_value="80.00", observed_at=now,
            ),
        ])
        session.flush()
        session.add(Notification(
            user_id=user.id, tracked_product_id=tracked.id, alert_id=alert.id, revision=1, episode=1,
            type="price_alert", product_title="Fone", observed_price=Decimal("80.00"),
            target_price=Decimal("90.00"), currency="BRL", observed_at=now,
        ))
        session.commit()


def rows(engine, sql: str, **params) -> list[tuple]:
    with engine.connect() as connection:
        return [tuple(row) for row in connection.execute(text(sql), params)]


def open_showcase(monkeypatch: pytest.MonkeyPatch, clock: dict[str, datetime]):
    """Vitrine ligada sobre o banco real, com o relógio de `clock["now"]`. Use com `yield from`."""
    engine = migrated_engine(monkeypatch)
    seed_personal_data(engine)
    monkeypatch.setenv("DISCOVERY_ENABLED", "true")
    monkeypatch.setenv("DISCOVERY_SERVICE_TOKEN", "t" * 32)
    monkeypatch.setenv("DISCOVERY_SYNTHETIC_ENABLED", "true")
    monkeypatch.setenv("APP_ENV", "local")

    def session():
        with Session(engine) as opened:
            yield opened

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[routes.current_time] = lambda: clock["now"]
    app.dependency_overrides[get_clock] = lambda: lambda: clock["now"]
    yield engine
    for dependency in (get_session, routes.current_time, get_clock):
        app.dependency_overrides.pop(dependency, None)
    engine.dispose()


def sign_in(engine) -> tuple[TestClient, uuid.UUID]:
    """Cliente com a sessão real de uma conta nova, e o identificador dela."""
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
        user_id = user.id
    client = TestClient(app)
    client.cookies.set("bestprice_session", token)
    return client, user_id


def load_scenario(engine) -> None:
    """Cenário da 0084 às 10h30. IDs crescentes de A a D reproduzem os desempates publicados."""
    def fixed_id(_offer, _args, kwargs):
        kwargs["id"] = uuid.UUID(int="ABCD".index(kwargs["external_id"]) + 1)

    event.listen(DiscoveryOffer, "init", fixed_id)
    try:
        ingest(engine, example("batch-1"), at(10))
        ingest(engine, example("batch-2"), at(10, 30))
    finally:
        event.remove(DiscoveryOffer, "init", fixed_id)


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
