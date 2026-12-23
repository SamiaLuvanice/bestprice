"""Regras puras de queda, mínimo e desconto da fonte (spec 0088). Sem banco nem relógio real."""

import random
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.discovery.assessment import (
    Coverage,
    PricePoint,
    SourceDiscount,
    assess,
    rank_opportunities,
)
from app.discovery.models import DiscoveryOffer

START = datetime(2027, 1, 15, 10, tzinfo=UTC)
NOW = START + timedelta(days=1)
HISTORY_FIELDS = (
    "previous_price", "previous_low", "absolute_change", "percentage_change", "low_difference",
    "changed_at", "coverage",
)


def points(*prices: str) -> list[PricePoint]:
    return [PricePoint(START + timedelta(hours=i), Decimal(price)) for i, price in enumerate(prices)]


def offer(price: str, number: int = 1, **overrides) -> DiscoveryOffer:
    facts = {
        "id": uuid.UUID(int=number), "source": "synthetic", "listing_id": "MLB2000", "catalog_id": "MLB1000",
        "seller_id": "loja-1", "variant": "azul", "currency": "BRL", "price": Decimal(price),
        "reference_price": None, "shipping": "excluded", "condition": "none", "available": True,
        "last_observed_at": START + timedelta(hours=12), "expires_at": NOW + timedelta(days=1),
    }
    return DiscoveryOffer(**{**facts, **overrides})


def evaluate(*prices: str, **overrides):
    return assess(offer(prices[-1], **overrides), points(*prices), NOW)


def without_history(result) -> bool:
    return all(getattr(result, name) is None for name in HISTORY_FIELDS)


def test_drop_above_the_previous_low():
    result = evaluate("379.00", "500.00", "400.00")
    assert result.reasons == ("price_drop", "above_low")
    assert (result.comparable_price, result.previous_price, result.previous_low) == (
        Decimal("400.00"), Decimal("500.00"), Decimal("379.00"),
    )
    assert (result.absolute_change, result.percentage_change) == (Decimal("-100.00"), Decimal("-20.00"))
    assert result.low_difference == Decimal("21.00")
    assert result.changed_at == START + timedelta(hours=2)
    assert result.coverage == Coverage(START, START + timedelta(hours=12))
    assert result.explanation == (
        "Preço 20,00% menor que o anterior comparável, de R$ 500,00. "
        "Está R$ 21,00 acima do menor já observado sem condições para este vendedor e variante."
    )


def test_drop_with_new_low():
    result = evaluate("950.00", "1000.00", "900.00")
    assert result.reasons == ("price_drop", "new_low")
    assert (result.percentage_change, result.low_difference) == (Decimal("-10.00"), Decimal("-50.00"))
    assert result.explanation == (
        "Preço 10,00% menor que o anterior comparável, de R$ 1.000,00. "
        "É o menor já observado sem condições para este vendedor e variante."
    )


def test_first_observation_has_no_drop_nor_low_even_with_a_source_reference():
    result = evaluate("100.00", reference_price=Decimal("150.00"))
    assert result.reasons == ("no_previous_price", "source_discount")
    assert result.comparable_price == Decimal("100.00")
    assert all(getattr(result, name) is None for name in HISTORY_FIELDS if name != "coverage")
    assert result.source_discount == SourceDiscount(Decimal("150.00"), Decimal("50.00"), Decimal("33.33"))


def test_repeated_values_do_not_simulate_changes():
    assert evaluate("500.00", "500.00").reasons == ("no_previous_price",)
    once, repeated = evaluate("379.00", "500.00", "400.00"), evaluate("379.00", "500.00", "400.00", "400.00")
    assert repeated == once  # inclusive o instante da mudança


@pytest.mark.parametrize(("current", "reasons", "difference"), [
    ("378.99", ("price_drop", "new_low"), "-0.01"),
    ("379.00", ("price_drop", "equals_low"), "0.00"),
    ("379.01", ("price_drop", "above_low"), "0.01"),
    ("500.01", ("price_increase", "above_low"), "121.01"),
])
def test_low_boundaries_by_one_cent(current, reasons, difference):
    result = evaluate("379.00", "500.00", current)
    assert result.reasons == reasons
    assert result.low_difference == Decimal(difference)


def test_increase_is_explained_and_never_an_opportunity():
    result = evaluate("80.00", "100.00")
    assert result.percentage_change == Decimal("25.00")
    assert result.explanation.startswith("Preço 25,00% maior que o anterior comparável, de R$ 80,00.")
    assert rank_opportunities([result]) == []


@pytest.mark.parametrize("series", [
    [], points("500.00"), points("0.00", "400.00"), points("500.00", "0.00", "400.00"),
])
def test_missing_or_invalid_history_produces_no_numbers(series):
    result = assess(offer("400.00"), series, NOW)
    assert result.reasons == ("incomplete_history",)
    assert result.comparable_price == Decimal("400.00")
    assert without_history(result)
    assert rank_opportunities([result]) == []


def test_validity_end_is_exclusive():
    subject, series = offer("80.00"), points("100.00", "80.00")
    before = assess(subject, series, subject.expires_at - timedelta(seconds=1))
    after = assess(subject, series, subject.expires_at)
    assert before.reasons == ("price_drop", "new_low")
    assert after.reasons == ("expired",)
    assert after.comparable_price is None and after.source_discount is None and without_history(after)
    assert rank_opportunities([before, after]) == [before]


@pytest.mark.parametrize(("overrides", "reason", "text"), [
    ({"condition": "coupon"}, "conditional", "cupom"),
    ({"condition": "pix"}, "conditional", "Pix"),
    ({"condition": "personal"}, "conditional", "benefício pessoal"),
    ({"available": False}, "ambiguous_context", "contexto"),
    ({"shipping": "unknown"}, "ambiguous_context", "contexto"),
    ({"catalog_id": "MLB2000"}, "ambiguous_context", "contexto"),
    ({"currency": "USD"}, "ambiguous_context", "contexto"),
])
def test_offers_without_a_plain_context_are_not_comparable(overrides, reason, text):
    result = evaluate("100.00", "80.00", **overrides)
    assert result.reasons == (reason,)
    assert result.comparable_price is None and without_history(result)
    assert text in result.explanation
    assert rank_opportunities([result]) == []


def test_source_discount_is_separate_from_the_observed_comparison():
    plain = evaluate("379.00", "500.00", "400.00")
    advertised = evaluate("379.00", "500.00", "400.00", reference_price=Decimal("800.00"))
    assert advertised.source_discount == SourceDiscount(Decimal("800.00"), Decimal("400.00"), Decimal("50.00"))
    assert advertised.reasons == (*plain.reasons, "source_discount")
    for name in (*HISTORY_FIELDS, "comparable_price", "explanation"):
        assert getattr(advertised, name) == getattr(plain, name)


def test_conditional_offer_keeps_the_source_discount_apart():
    result = evaluate("90.00", condition="coupon", reference_price=Decimal("100.00"))
    assert result.reasons == ("conditional", "source_discount")
    assert result.source_discount.percentage == Decimal("10.00")


@pytest.mark.parametrize("reference", [None, "400.00", "399.99"])
def test_reference_not_above_the_price_is_not_a_discount(reference):
    value = Decimal(reference) if reference else None
    result = evaluate("400.00", reference_price=value)
    assert result.source_discount is None and "source_discount" not in result.reasons


@pytest.mark.parametrize(("previous", "current", "expected"), [
    ("200.00", "199.99", "-0.01"),  # 0,005% exato: meio para cima em módulo
    ("200.00", "200.01", "0.01"),
    ("300.00", "200.00", "-33.33"),
    ("300.00", "100.00", "-66.67"),
])
def test_percentage_rounds_half_up_once(previous, current, expected):
    assert str(evaluate(previous, current).percentage_change) == expected


@pytest.mark.parametrize(("previous", "current", "percentage", "text"), [
    ("1000000.00", "999999.99", "0.00", "Preço R$ 0,01 menor que o anterior comparável, de R$ 1.000.000,00."),
    ("10000.00", "0.01", "-100.00", "Preço R$ 9.999,99 menor que o anterior comparável, de R$ 10.000,00."),
])
def test_misleading_rounded_percentage_is_explained_by_amount(previous, current, percentage, text):
    result = evaluate(previous, current)
    assert str(result.percentage_change) == percentage
    assert result.reasons == ("price_drop", "new_low")
    assert result.explanation.startswith(text)


def test_doubling_the_price_keeps_the_percentage_in_the_text():
    assert evaluate("50.00", "100.00").explanation.startswith("Preço 100,00% maior")


def test_series_order_and_later_points_do_not_change_the_result():
    series = points("379.00", "500.00", "400.00")
    expected = assess(offer("400.00"), series, NOW)
    assert assess(offer("400.00"), list(reversed(series)), NOW) == expected
    # Um lote confirmado depois da leitura da oferta não pode entrar na base do preço antigo.
    later = PricePoint(START + timedelta(hours=13), Decimal("300.00"))
    assert assess(offer("400.00"), [*series, later], NOW) == expected


@pytest.mark.parametrize("source", ["display-only", "unknown"])
def test_source_without_history_rights_shows_only_the_current_price(source):
    result = evaluate("100.00", "80.00", source=source, reference_price=Decimal("150.00"))
    assert result.reasons == ("history_not_allowed",)
    assert result.comparable_price == Decimal("80.00")
    assert result.source_discount is None and without_history(result)
    assert rank_opportunities([result]) == []


def test_restricted_source_never_gets_a_computed_discount_when_conditional():
    result = evaluate("80.00", source="display-only", condition="pix", reference_price=Decimal("150.00"))
    assert result.reasons == ("conditional",)
    assert result.source_discount is None


def test_opportunities_have_a_stable_order_for_any_input_order():
    def ranked(number, *prices, shift=0):
        series = [PricePoint(p.observed_at + timedelta(minutes=shift), p.price) for p in points(*prices)]
        return assess(offer(prices[-1], number), series, NOW)

    expected = [
        ranked(9, "100.00", "70.00"),  # novo mínimo, 30%
        ranked(8, "100.00", "80.00", shift=5),  # novo mínimo, 20%, mudança mais recente
        ranked(2, "100.00", "80.00"),  # empate total: identificador
        ranked(3, "200.00", "160.00"),
        ranked(1, "10.00", "100.00", "50.00"),  # 50%, mas acima do mínimo
    ]
    ignored = [ranked(4, "100.00"), ranked(5, "100.00", "120.00")]
    generator = random.Random(88)
    for _ in range(20):
        shuffled = [*expected, *ignored]
        generator.shuffle(shuffled)
        assert [a.offer_id.int for a in rank_opportunities(shuffled)] == [9, 8, 2, 3, 1]
