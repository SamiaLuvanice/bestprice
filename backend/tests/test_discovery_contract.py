"""Contrato offline da #460. Estes modelos não fazem parte da aplicação."""

import json
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import pytest
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from app.marketplace.url import InvalidProductUrl, parse_product_url

SPEC = (
    Path(__file__).resolve().parents[2] / "specs/0084-contrato-ofertas-lotes-sinteticos"
)


def example(name):
    return json.loads((SPEC / f"examples/v1/{name}.json").read_text(encoding="utf-8"))


def check_instant(value: str) -> str:
    datetime.fromisoformat(value)
    return value


Instant = Annotated[
    str,
    Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"),
    AfterValidator(check_instant),
]
Money = Annotated[
    str, Field(pattern=r"^(0\.(0[1-9]|[1-9][0-9])|[1-9][0-9]{0,9}\.[0-9]{2})$")
]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"\S")]
MLB = Annotated[str, Field(pattern=r"^MLB[0-9]+$", max_length=64)]
DESTINATION = r"^https://ofertas\.invalid/[a-zA-Z0-9-]+$"
SafeURL = Annotated[str, Field(pattern=DESTINATION, max_length=2048)]


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Envelope(Document):
    version: Annotated[int, Field(ge=1, le=1)]
    source: Literal["synthetic"]


class Facts(Document):
    catalog_id: MLB | None
    listing_id: MLB | None
    seller_id: Identifier
    variant: Identifier
    title: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=80)
    image_url: SafeURL | None
    destination: str = Field(min_length=1, max_length=2048)
    currency: Literal["BRL"]
    price: Money | None
    reference_price: Money | None
    shipping: Literal["excluded", "separate", "unknown"]
    condition: Literal["none", "coupon", "pix", "personal"]
    available: bool
    observed_at: Instant
    expires_at: Instant | None
    evidence: Literal["third_party"]


class Entry(Facts):
    external_id: Identifier
    campaign_id: Identifier


class Batch(Envelope):
    run_id: Identifier
    items: list[Entry] = Field(min_length=1, max_length=100)


def test_money_is_positive_decimal_text_or_unknown():
    validate = TypeAdapter(Money | None).validate_python
    for price in ("0.01", "99.90", None):
        assert validate(price) == price
    for price in (90, "0.00", "-1.00", "1e2", "10.1", "01.00", "10000000000.00"):
        with pytest.raises(ValidationError):
            validate(price)


@pytest.mark.parametrize(
    "field,value",
    [
        ("price", 100),
        ("currency", "USD"),
        ("observed_at", "2027-01-15T10:00:00"),
        ("expires_at", "2027-02-30T10:00:00Z"),
        ("evidence", "official"),
        ("extra", "não previsto"),
    ],
)
def test_invalid_entry_reports_exact_field(field, value):
    data = example("batch-1")
    data["items"][0][field] = value
    with pytest.raises(ValidationError) as error:
        Batch.model_validate(data)
    assert [e["loc"] for e in error.value.errors()] == [("items", 0, field)]


class Outcome(Document):
    index: int = Field(ge=0)
    external_id: Identifier
    reason: Literal[
        "first",
        "changed",
        "unchanged",
        "conditional",
        "stale",
        "duplicate",
        "invalid_destination",
        "ambiguous_listing",
        "unknown_validity",
        "expired",
        "unavailable",
        "missing_price",
        "unknown_shipping",
        "future",
    ]


class Result(Envelope):
    run_id: Identifier
    counts: dict[str, int]
    results: list[Outcome]


class Offer(Envelope, Facts):
    id: Identifier
    listing_id: MLB
    destination: SafeURL
    price: Money
    shipping: Literal["excluded", "separate"]
    expires_at: Instant
    available: Literal[True]
    comparable_price: Money | None
    previous_price: Money | None

    @model_validator(mode="after")
    def check_price_context(self):
        if self.condition == "none":
            if self.comparable_price != self.price:
                raise ValueError("Preço livre divergente")
        elif self.comparable_price is not None or self.previous_price is not None:
            raise ValueError("Condição não admite comparação")
        if self.catalog_id == self.listing_id or self.expires_at <= self.observed_at:
            raise ValueError("Identidade ou vigência inválida")
        return self


class Page(Envelope):
    items: list[Offer] = Field(max_length=50)
    next_cursor: str | None
    empty_reason: Literal["empty", "no_match"] | None


def parse_batch(payload):
    if len(payload) > 262144:
        raise ValueError("payload_too_large")
    return Batch.model_validate_json(payload)


def test_documented_limits_and_version():
    data = example("batch-1")
    data["items"] = data["items"][:1] * 100
    assert len(Batch.model_validate(data).items) == 100
    for field, value in (
        ("version", 2),
        ("source", "official"),
        ("items", []),
        ("items", data["items"] + data["items"][:1]),
    ):
        with pytest.raises(ValidationError) as error:
            Batch.model_validate({**data, field: value})
        assert error.value.errors()[0]["loc"] == (field,)

    payload = json.dumps(data, ensure_ascii=False).encode().ljust(262144)
    assert len(payload) == 262144
    assert parse_batch(payload).run_id == "lote-1"
    with pytest.raises(ValueError, match="payload_too_large"):
        parse_batch(payload + b" ")


def test_page_boundaries_and_empty_states():
    data = example("list")
    full = data["items"][:1] * 50
    assert len(Page.model_validate({**data, "items": full}).items) == 50
    with pytest.raises(ValidationError) as error:
        Page.model_validate({**data, "items": full + full[:1]})
    assert error.value.errors()[0]["loc"] == ("items",)
    for reason in ("empty", "no_match"):
        page = Page.model_validate({**data, "items": [], "empty_reason": reason})
        assert page.items == [] and page.next_cursor is None


class ErrorBody(Document):
    code: Identifier
    field: str | None
    message: str = Field(min_length=1, max_length=160)


class Failure(Document):
    status: int
    body: ErrorBody


def test_safe_error_examples():
    expected = {
        "invalid_json": 400,
        "unauthenticated": 401,
        "forbidden": 403,
        "synthetic_forbidden": 403,
        "not_found": 404,
        "run_conflict": 409,
        "expired": 410,
        "payload_too_large": 413,
        "invalid_field": 422,
        "unsupported_version": 422,
        "invalid_cursor": 422,
        "invalid_range": 422,
        "rate_limited": 429,
        "disabled": 503,
        "source_unavailable": 503,
    }
    failures = TypeAdapter(list[Failure]).validate_python(example("errors"))
    assert len(failures) == len(expected)
    assert {f.body.code: f.status for f in failures} == expected
    for failure in failures:
        assert "://" not in failure.body.message


@pytest.mark.parametrize("condition", ["coupon", "pix", "personal"])
def test_conditional_read_cannot_claim_comparable_price(condition):
    data = {**example("detail"), "condition": condition}
    assert Offer.model_validate(data).comparable_price is None
    for field in ("previous_price", "comparable_price"):
        with pytest.raises(ValidationError):
            Offer.model_validate({**data, field: "90.00"})


class Step(Document):
    at: Instant
    request: Literal["batch-1", "batch-2"] | None
    response: Literal["result-1", "result-2"] | None
    visible: list[Identifier]
    comparable: list[Identifier]
    history_size: int


def rejection(item, now):
    if not re.fullmatch(DESTINATION, item.destination):
        return "invalid_destination"
    if not item.listing_id or item.listing_id == item.catalog_id:
        return "ambiguous_listing"
    if not item.expires_at:
        return "unknown_validity"
    if item.expires_at <= now:
        return "expired"
    if not item.available:
        return "unavailable"
    if item.price is None:
        return "missing_price"
    if item.shipping == "unknown":
        return "unknown_shipping"
    if item.observed_at > now:
        return "future"
    return None


def check_batch(batch, result, now, latest, history):
    assert batch.run_id == result.run_id
    assert result.counts == Counter(row.reason for row in result.results)
    # A resposta continua na ordem original. Só o desempate muda a ordem de análise.
    pairs = enumerate(zip(batch.items, result.results, strict=True))

    def priority(pair):
        item, _ = pair[1]
        return item.observed_at, item.condition != "none", item.external_id

    for index, (item, row) in sorted(pairs, key=priority):
        assert (index, item.external_id) == (row.index, row.external_id)
        if reason := rejection(item, now):
            assert row.reason == reason
            continue

        key = (item.listing_id, item.seller_id, item.variant)
        previous = latest.get(key)
        if previous and previous.observed_at >= item.observed_at:
            assert row.reason == (
                "duplicate" if previous.observed_at == item.observed_at else "stale"
            )
            continue

        latest[key] = item
        if item.condition != "none":
            assert row.reason == "conditional"
            continue
        prices = history.setdefault(key, [])
        if prices and prices[-1] == item.price:
            assert row.reason == "unchanged"
        else:
            assert row.reason == ("changed" if prices else "first")
            prices.append(item.price)


def test_scenario_matches_contract():
    steps = TypeAdapter(list[Step]).validate_python(example("scenario"))
    assert [s.at for s in steps] == [
        f"2027-01-15T{t}:00Z" for t in ("10:00", "10:05", "10:30", "11:00")
    ]
    assert [s.request for s in steps] == ["batch-1", "batch-1", "batch-2", None]
    assert [s.response for s in steps] == ["result-1", "result-1", "result-2", None]
    assert [s.history_size for s in steps] == [3, 3, 4, 4]
    latest, history, runs = {}, {}, {}
    for step in steps:
        if step.request:
            batch = Batch.model_validate(example(step.request))
            result = Result.model_validate(example(step.response))
            if batch.run_id in runs:
                assert runs[batch.run_id] == (batch, result)
            else:
                runs[batch.run_id] = (batch, result)
                check_batch(batch, result, step.at, latest, history)
        visible = [item for item in latest.values() if step.at < item.expires_at]
        visible.sort(key=lambda item: item.external_id)
        visible.sort(key=lambda item: item.observed_at, reverse=True)
        assert [i.external_id for i in visible] == step.visible
        assert [
            i.external_id for i in visible if i.condition == "none"
        ] == step.comparable
        assert sum(map(len, history.values())) == step.history_size
    assert steps[-1].visible == ["A", "C", "D"]
    assert sorted(history.values()) == [["100.00", "80.00"], ["99.90"], ["99.90"]]
    assert [len(b.items) for b, _ in runs.values()] == [12, 2]
    assert runs["lote-1"][1].counts == {
        "first": 3,
        "conditional": 1,
        "duplicate": 1,
        "ambiguous_listing": 2,
        "unknown_validity": 1,
        "expired": 1,
        "missing_price": 1,
        "unavailable": 1,
        "invalid_destination": 1,
    }
    assert runs["lote-2"][1].counts == {"changed": 1, "unchanged": 1}


def test_listing_identity_and_projection():
    first = Batch.model_validate(example("batch-1"))
    second = Batch.model_validate(example("batch-2"))
    a, b, c, other, d = first.items[:5]
    assert a.campaign_id != other.campaign_id
    assert a.listing_id == b.listing_id == other.listing_id != a.catalog_id
    assert a.variant == other.variant != b.variant
    assert a.seller_id == other.seller_id == b.seller_id != c.seller_id
    assert a.catalog_id == c.catalog_id and c.listing_id != a.listing_id
    assert a.price == "100.00" and d.condition == "coupon" and d.price == "90.00"
    page = Page.model_validate(example("list"))
    assert page.next_cursor is page.empty_reason is None
    assert [o.id for o in page.items] == ["A", "C", "B", "D"]
    for item, offer in zip([*second.items, b, d], page.items, strict=True):
        assert offer.id == item.external_id
        assert offer.model_dump(include=set(Facts.model_fields)) == item.model_dump(
            include=set(Facts.model_fields)
        )
        assert offer.previous_price == ("100.00" if offer.id == "A" else None)
    assert page.items[0].reference_price == "150.00"
    assert page.items[0].price == "80.00"
    assert Offer.model_validate(example("detail")) == page.items[-1]


def test_price_filter_and_tie_across_pages():
    page = Page.model_validate(example("list"))
    comparable = [o for o in page.items if o.comparable_price is not None]
    assert {
        o.id
        for o in comparable
        if Decimal("80.00") <= Decimal(o.comparable_price) <= Decimal("100.00")
    } == {"A", "B", "C"}
    ordered = sorted(comparable, key=lambda o: (Decimal(o.comparable_price), o.id))
    assert [o.id for o in ordered] == ["A", "B", "C"]
    assert ordered[1].price == ordered[2].price == "99.90"

    def read_page(cursor=None):
        remaining = ordered
        if cursor:
            amount, last_id = cursor.split(":")
            remaining = [
                o
                for o in ordered
                if (Decimal(o.price), o.id) > (Decimal(amount), last_id)
            ]
        items = remaining[:2]
        token = f"{items[-1].price}:{items[-1].id}" if len(remaining) > 2 else None
        return Page(
            version=1,
            source="synthetic",
            items=items,
            next_cursor=token,
            empty_reason=None,
        )

    first = read_page()
    assert first.next_cursor == "99.90:B"
    last = read_page(first.next_cursor)
    assert last.next_cursor is None
    assert [o.id for o in first.items + last.items] == ["A", "B", "C"]


def test_catalog_selection_is_independent_from_exit_link():
    url = "https://www.mercadolivre.com.br/fone/p/MLB1000?pdp_filters="
    selected = "item_id:MLB2000"
    assert parse_product_url(url + selected + "|" + selected).external_id == "MLB2000"
    for filters in ("", "item_id:MLB1000", selected + "|item_id:MLB2001"):
        with pytest.raises(InvalidProductUrl):
            parse_product_url(url + filters)


@pytest.mark.parametrize("external_id,condition", [("A2", "none"), ("0", "coupon")])
def test_preferred_campaign_does_not_depend_on_input_order(external_id, condition):
    data = example("batch-1")
    winner, loser = data["items"][0], data["items"][3]
    data["items"] = [
        {**loser, "external_id": external_id, "condition": condition},
        winner,
    ]
    result = Result.model_validate(
        {
            "version": 1,
            "source": "synthetic",
            "run_id": "lote-1",
            "counts": {"duplicate": 1, "first": 1},
            "results": [
                {"index": 0, "external_id": external_id, "reason": "duplicate"},
                {"index": 1, "external_id": "A", "reason": "first"},
            ],
        }
    )
    check_batch(Batch.model_validate(data), result, winner["observed_at"], {}, {})
