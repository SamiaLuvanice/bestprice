"""Regras puras da ingestão (spec 0086). Sem banco, sem rede e com relógio fixo."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.discovery.rules import Current, evaluate
from app.discovery.schemas import Batch

SPEC = Path(__file__).resolve().parents[2] / "specs/0084-contrato-ofertas-lotes-sinteticos/examples/v1"


def example(name):
    return json.loads((SPEC / f"{name}.json").read_text(encoding="utf-8"))


def at(hour, minute=0):
    return datetime(2027, 1, 15, hour, minute, tzinfo=UTC)


def run(batch_name, now, current=None):
    batch = Batch.model_validate(example(batch_name))
    return batch, evaluate(batch.items, now, current or {})


def reasons(evaluation):
    return [(o.index, o.external_id, o.reason) for o in evaluation.outcomes]


def expected(result_name):
    return [(r["index"], r["external_id"], r["reason"]) for r in example(result_name)["results"]]


def current_after_batch_1():
    batch, first = run("batch-1", at(10))
    return batch, first, {
        key: Current(observed_at=update.entry.observed_instant, series_price=update.series_price)
        for key, update in first.offers.items()
    }


def test_batch_1_matches_reference_result():
    _, evaluation = run("batch-1", at(10))
    assert reasons(evaluation) == expected("result-1")
    assert evaluation.counts == example("result-1")["counts"]


def test_batch_1_keeps_three_comparable_series_and_one_conditional_offer():
    _, evaluation = run("batch-1", at(10))
    assert len(evaluation.offers) == 4
    points = sorted((p.key[0], p.reason, p.price) for p in evaluation.points)
    assert points == [
        ("MLB2000", "first", Decimal("99.90")),
        ("MLB2000", "first", Decimal("100.00")),
        ("MLB2001", "first", Decimal("99.90")),
    ]
    conditional = [u for u in evaluation.offers.values() if u.entry.external_id == "D"]
    assert conditional[0].series_price is None


def test_batch_2_after_batch_1_changes_a_and_only_renews_c():
    _, _, current = current_after_batch_1()
    _, evaluation = run("batch-2", at(10, 30), current)
    assert reasons(evaluation) == expected("result-2")
    assert [(p.entry_external_id, p.reason, p.price) for p in evaluation.points] == [
        ("A", "changed", Decimal("80.00")),
    ]
    renewed = {u.entry.external_id: u for u in evaluation.offers.values()}
    assert renewed["C"].series_price == Decimal("99.90")
    assert renewed["C"].changed is False and renewed["A"].changed is True


def test_resending_batch_1_later_is_all_duplicate_not_stale():
    _, _, current = current_after_batch_1()
    _, evaluation = run("batch-1", at(10, 5), current)
    accepted = {"first": "duplicate", "conditional": "duplicate"}
    for outcome, original in zip(evaluation.outcomes, expected("result-1"), strict=True):
        assert outcome.reason == accepted.get(original[2], original[2])
    assert evaluation.points == []


def test_older_observation_is_stale_and_does_not_replace_the_latest():
    _, _, current = current_after_batch_1()
    data = example("batch-2")
    data["items"] = data["items"][:1]
    data["items"][0]["observed_at"] = "2027-01-15T09:30:00Z"
    data["items"][0]["price"] = "70.00"
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), current)
    assert reasons(evaluation) == [(0, "A", "stale")]
    assert evaluation.offers == {} and evaluation.points == []


def test_same_price_later_observation_is_unchanged_without_a_series_point():
    _, _, current = current_after_batch_1()
    data = example("batch-2")
    data["items"] = data["items"][1:]  # C com o mesmo preço
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), current)
    assert reasons(evaluation) == [(0, "C", "unchanged")]
    assert evaluation.points == []
    assert next(iter(evaluation.offers.values())).changed is False


@pytest.mark.parametrize("condition", ["pix", "personal", "coupon"])
def test_conditional_price_never_feeds_the_series(condition):
    data = example("batch-2")
    data["items"] = data["items"][:1]
    data["items"][0]["condition"] = condition
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), {})
    assert reasons(evaluation) == [(0, "A", "conditional")]
    assert evaluation.points == []
    assert next(iter(evaluation.offers.values())).series_price is None


def test_conditional_after_series_keeps_the_series_price():
    _, _, current = current_after_batch_1()
    data = example("batch-2")
    data["items"] = data["items"][:1]
    data["items"][0].update(condition="coupon", price="60.00")
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), current)
    offer = next(iter(evaluation.offers.values()))
    assert reasons(evaluation) == [(0, "A", "conditional")]
    assert offer.series_price == Decimal("100.00") and offer.entry.condition == "coupon"


@pytest.mark.parametrize("change,reason", [
    ({"shipping": "unknown"}, "unknown_shipping"),
    ({"observed_at": "2027-01-15T10:31:00Z"}, "future"),
    ({"available": False}, "unavailable"),
    ({"price": None}, "missing_price"),
    ({"expires_at": "2027-01-15T10:30:00Z"}, "expired"),
    ({"expires_at": None}, "unknown_validity"),
    ({"destination": "https://exemplo.com.br/a"}, "invalid_destination"),
    ({"listing_id": "MLB1000", "catalog_id": "MLB1000"}, "ambiguous_listing"),
])
def test_refusal_reasons_leave_existing_offer_untouched(change, reason):
    _, _, current = current_after_batch_1()
    data = example("batch-2")
    data["items"] = data["items"][:1]
    data["items"][0].update(change)
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), current)
    assert reasons(evaluation) == [(0, "A", reason)]
    assert evaluation.offers == {} and evaluation.points == []


def test_first_applicable_refusal_wins_in_contract_order():
    data = example("batch-2")
    data["items"] = data["items"][:1]
    data["items"][0].update(destination="https://x.com/a", available=False, price=None)
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), {})
    assert reasons(evaluation) == [(0, "A", "invalid_destination")]


@pytest.mark.parametrize("external_id,condition", [("A2", "none"), ("0", "coupon")])
def test_preferred_campaign_does_not_depend_on_input_order(external_id, condition):
    data = example("batch-1")
    winner, loser = data["items"][0], data["items"][3]
    data["items"] = [{**loser, "external_id": external_id, "condition": condition}, winner]
    evaluation = evaluate(Batch.model_validate(data).items, at(10), {})
    assert reasons(evaluation) == [(0, external_id, "duplicate"), (1, "A", "first")]


def test_same_instant_prefers_unconditional_then_lowest_external_id_then_position():
    data = example("batch-1")
    base = data["items"][0]
    data["items"] = [
        {**base, "external_id": "Z", "condition": "none"},
        {**base, "external_id": "M", "condition": "coupon"},
        {**base, "external_id": "B", "condition": "none"},
        {**base, "external_id": "B", "condition": "none"},
    ]
    evaluation = evaluate(Batch.model_validate(data).items, at(10), {})
    assert reasons(evaluation) == [(0, "Z", "duplicate"), (1, "M", "duplicate"), (2, "B", "first"), (3, "B", "duplicate")]


def test_same_identity_two_instants_in_one_batch_yields_first_then_changed():
    data = example("batch-1")
    first, later = dict(data["items"][0]), dict(data["items"][0])
    later.update(external_id="A9", observed_at="2027-01-15T10:20:00Z", price="95.00")
    data["items"] = [later, first]
    evaluation = evaluate(Batch.model_validate(data).items, at(10, 30), {})
    assert reasons(evaluation) == [(0, "A9", "changed"), (1, "A", "first")]
    assert [p.price for p in evaluation.points] == [Decimal("100.00"), Decimal("95.00")]
    assert next(iter(evaluation.offers.values())).entry.external_id == "A9"
