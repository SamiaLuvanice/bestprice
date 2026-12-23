"""Corpo do lote de ofertas (contrato v1 da spec 0084). Todos os campos são obrigatórios."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

SUPPORTED_VERSION = 1
MAX_ITEMS = 100
MAX_BODY_BYTES = 262144
DESTINATION_PATTERN = r"^https://ofertas\.invalid/[a-zA-Z0-9-]+$"


def _no_nul(value: str) -> str:
    # O PostgreSQL não guarda NUL em texto: sem esta recusa o lote viraria 503 e seria repetido para sempre.
    if "\x00" in value:
        raise ValueError("caractere nulo")
    return value


def _check_instant(value: str) -> str:
    datetime.fromisoformat(value)  # datas impossíveis (30/02) falham aqui
    return value


Instant = Annotated[
    str,
    Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"),
    AfterValidator(_check_instant),
]
Money = Annotated[str, Field(pattern=r"^(0\.(0[1-9]|[1-9][0-9])|[1-9][0-9]{0,9}\.[0-9]{2})$")]
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^\S+$"), AfterValidator(_no_nul)]
Text = Annotated[str, AfterValidator(_no_nul)]
Marketplace = Annotated[str, Field(pattern=r"^MLB[0-9]+$", max_length=64)]
SafeUrl = Annotated[str, Field(pattern=DESTINATION_PATTERN, max_length=2048)]


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(UTC)


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    external_id: Identifier
    campaign_id: Identifier
    catalog_id: Marketplace | None
    listing_id: Marketplace | None
    seller_id: Identifier
    variant: Identifier
    title: Text = Field(min_length=1, max_length=200)
    category: Text = Field(min_length=1, max_length=80)
    image_url: SafeUrl | None
    destination: Text = Field(min_length=1, max_length=2048)
    currency: Literal["BRL"]
    price: Money | None
    reference_price: Money | None
    shipping: Literal["excluded", "separate", "unknown"]
    condition: Literal["none", "coupon", "pix", "personal"]
    available: bool
    observed_at: Instant
    expires_at: Instant | None
    evidence: Literal["third_party"]

    @property
    def observed_instant(self) -> datetime:
        return parse_instant(self.observed_at)

    @property
    def expires_instant(self) -> datetime | None:
        return parse_instant(self.expires_at) if self.expires_at else None

    @property
    def price_amount(self) -> Decimal | None:
        return Decimal(self.price) if self.price is not None else None

    @property
    def reference_amount(self) -> Decimal | None:
        return Decimal(self.reference_price) if self.reference_price is not None else None


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Annotated[int, Field(strict=True, ge=1, le=1)]
    source: Literal["synthetic"]
    run_id: Identifier
    items: list[Entry] = Field(min_length=1, max_length=MAX_ITEMS)


class ExecutionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Annotated[int, Field(strict=True, ge=1, le=1)]
    source: Literal["synthetic"]
    # Hora cheia: o disparo manual e o da agenda na mesma hora geram a mesma chave.
    window: Annotated[Instant, Field(pattern=r"T[0-9]{2}:00:00Z$")]
