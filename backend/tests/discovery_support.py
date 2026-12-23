"""Apoio dos testes de integração da ingestão de ofertas (spec 0086). Não é um módulo de teste."""

import json
import os
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from alembic import command
from app.discovery import service
from app.discovery.routes import parse_batch
from app.products.models import (
    Notification,
    PriceAlert,
    PriceHistory,
    Product,
    ProductEvent,
    TrackedProduct,
    User,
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
