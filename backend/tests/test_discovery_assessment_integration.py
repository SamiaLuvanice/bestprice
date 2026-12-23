"""Avaliação de preço sobre ofertas ingeridas em PostgreSQL real (spec 0088)."""

from datetime import timedelta
from decimal import Decimal

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.discovery.assessment import rank_opportunities
from app.discovery.models import DiscoveryOffer
from app.discovery.service import assess_offers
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


@pytest.fixture
def engine(monkeypatch):
    engine = migrated_engine(monkeypatch)
    seed_personal_data(engine)
    yield engine
    engine.dispose()


def send(engine, price: str, minute: int, **overrides) -> str:
    """Um lote de uma entrada, observada às 10h + `minute`. Devolve o motivo da ingestão."""
    observed = at(10, minute)
    entry = {
        **example("batch-1")["items"][0], "price": price, "reference_price": None,
        "observed_at": observed.strftime("%Y-%m-%dT%H:%M:%SZ"), **overrides,
    }
    run_id = f"{entry['external_id']}-{minute}-{price}"
    document = {"version": 1, "source": "synthetic", "run_id": run_id, "items": [entry]}
    return ingest(engine, document, at(10, 59))["results"][0]["reason"]


def assessments(engine, now) -> dict[str, object]:
    with Session(engine) as session:
        offers = list(session.scalars(select(DiscoveryOffer).order_by(DiscoveryOffer.id)))
        return {o.external_id: a for o, a in zip(offers, assess_offers(session, offers, now), strict=True)}


@pytest.mark.parametrize(("prices", "reasons", "percentage", "difference"), [
    (("379.00", "500.00", "400.00"), ("price_drop", "above_low"), "-20.00", "21.00"),
    (("950.00", "1000.00", "900.00"), ("price_drop", "new_low"), "-10.00", "-50.00"),
])
def test_issue_examples_after_real_ingestion(engine, prices, reasons, percentage, difference):
    for minute, price in enumerate(prices):
        send(engine, price, minute)
    result = assessments(engine, at(11))["A"]
    assert result.reasons == reasons
    assert (result.percentage_change, result.low_difference) == (Decimal(percentage), Decimal(difference))
    assert (result.coverage.starts_at, result.changed_at) == (at(10), at(10, 2))


def test_reference_scenario_matches_the_published_list(engine):
    ingest(engine, example("batch-1"), at(10))
    first = assessments(engine, at(10))
    assert first["A"].previous_price is None and first["A"].source_discount.amount == Decimal("50.00")

    ingest(engine, example("batch-2"), at(10, 30))
    result = assessments(engine, at(10, 30))

    def text(value):
        return None if value is None else str(value)

    published = {i["id"]: (i["comparable_price"], i["previous_price"]) for i in example("list")["items"]}
    assert {k: (text(a.comparable_price), text(a.previous_price)) for k, a in result.items()} == published
    assert rank_opportunities(result.values()) == [result["A"]]
    later = assessments(engine, at(11))
    assert later["B"].reasons == ("expired",) and later["C"].comparable_price == Decimal("99.90")


def test_repeated_price_extends_coverage_without_moving_the_change(engine):
    send(engine, "500.00", 0)
    send(engine, "400.00", 1)
    before = assessments(engine, at(11))["A"]
    assert send(engine, "400.00", 9) == "unchanged"
    after = assessments(engine, at(11))["A"]
    assert (after.reasons, after.percentage_change, after.changed_at) == (
        before.reasons, before.percentage_change, before.changed_at,
    )
    assert (before.coverage.ends_at, after.coverage.ends_at) == (at(10, 1), at(10, 9))


def test_late_observation_does_not_change_the_assessment(engine):
    send(engine, "500.00", 1)
    send(engine, "400.00", 5)
    before = assessments(engine, at(11))
    assert send(engine, "100.00", 3) == "stale"
    assert assessments(engine, at(11)) == before


@pytest.mark.parametrize("change", [
    {"seller_id": "loja-9"}, {"variant": "verde"}, {"listing_id": "MLB9999"},
])
def test_another_seller_variant_or_listing_starts_its_own_base(engine, change):
    send(engine, "500.00", 0)
    send(engine, "300.00", 1)
    send(engine, "400.00", 2, external_id="outra", **change)
    result = assessments(engine, at(11))
    assert result["outra"].reasons == ("no_previous_price",)
    assert result["outra"].explanation == (
        "Ainda não observamos outro preço sem condições para este vendedor e variante."
    )
    assert result["A"].reasons == ("price_drop", "new_low")


def test_condition_suspends_the_comparison_and_does_not_enter_the_base(engine):
    send(engine, "500.00", 0)
    send(engine, "50.00", 1, condition="coupon")
    assert assessments(engine, at(11))["A"].reasons == ("conditional",)
    send(engine, "400.00", 2)
    result = assessments(engine, at(11))["A"]
    assert result.reasons == ("price_drop", "new_low") and result.previous_low == Decimal("500.00")
    # O cupom de R$ 50,00 foi observado, então a frase precisa dizer que o mínimo é sem condições.
    assert "menor já observado sem condições" in result.explanation


def test_batch_committed_between_the_two_reads_does_not_mix_prices(engine):
    send(engine, "500.00", 0)
    send(engine, "400.00", 1)
    with Session(engine) as session:
        offers = list(session.scalars(select(DiscoveryOffer)))
        send(engine, "300.00", 2)
        result = assess_offers(session, offers, at(11))[0]
    assert (result.comparable_price, result.previous_price) == (Decimal("400.00"), Decimal("500.00"))


def test_source_without_history_rights_never_reads_the_series(engine):
    send(engine, "500.00", 0)
    send(engine, "400.00", 1)
    with engine.begin() as connection:
        connection.exec_driver_sql("UPDATE discovery_offers SET source = 'display-only'")
    statements: list[str] = []
    event.listen(engine, "before_cursor_execute", lambda *args: statements.append(args[2]))
    result = assessments(engine, at(11))["A"]
    assert result.reasons == ("history_not_allowed",) and result.coverage is None
    assert statements and not any("discovery_price_observations" in sql for sql in statements)


def test_assessing_is_repeatable_and_writes_nothing(engine):
    ingest(engine, example("batch-1"), at(10))
    ingest(engine, example("batch-2"), at(10, 30))
    tables = (*DISCOVERY_TABLES, *PERSONAL_TABLES)
    before = snapshot(engine, tables)
    now = at(10, 30) + timedelta(seconds=1)
    assert assessments(engine, now) == assessments(engine, now)
    assert snapshot(engine, tables) == before
