"""Spec 0066: índice (product_id, price) de price_history; upgrade e downgrade reais no PostgreSQL."""

import os

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command

PREVIOUS_REVISION = "20261122sessionabs"
INDEX = "ix_price_history_product_price"


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch):
    test_url = os.environ.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.skip("TEST_DATABASE_URL não configurada para integração PostgreSQL")
    monkeypatch.setenv("DATABASE_URL", test_url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(test_url.replace("postgresql://", "postgresql+psycopg://", 1))
    yield engine
    engine.dispose()
    command.upgrade(Config("alembic.ini"), "head")  # o banco de teste sempre volta ao head


def _indexes(engine) -> dict[str, list[str]]:
    return {index["name"]: index["column_names"] for index in inspect(engine).get_indexes("price_history")}


def test_upgrade_creates_and_downgrade_drops_the_price_index(engine) -> None:
    assert _indexes(engine)[INDEX] == ["product_id", "price"]
    command.downgrade(Config("alembic.ini"), PREVIOUS_REVISION)
    assert INDEX not in _indexes(engine)
    command.upgrade(Config("alembic.ini"), "head")
    assert _indexes(engine)[INDEX] == ["product_id", "price"]
