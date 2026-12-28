"""Parâmetros e respostas da consulta de ofertas (contrato da spec 0089) e dos favoritos (0091)."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.discovery.schemas import Money, Text, no_nul

Sort = Literal["recent", "price_asc", "price_desc", "opportunity"]
Price = Annotated[Money, AfterValidator(Decimal)]
# Os limites vêm antes da função de `Text`: depois dela, o Pydantic mediria o texto ainda com espaços.
Search = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200), AfterValidator(no_nul),
]


class ListQuery(BaseModel):
    # Um parâmetro digitado errado não pode virar uma lista sem filtro.
    model_config = ConfigDict(extra="forbid")

    q: Search | None = None
    category: Annotated[Text, Field(min_length=1, max_length=80)] | None = None
    min_price: Price | None = None
    max_price: Price | None = None
    sort: Sort = "recent"
    limit: Annotated[int, Field(ge=1, le=50)] = 20
    cursor: str | None = None


class FavoritesQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: Annotated[int, Field(ge=1, le=50)] = 20
    cursor: str | None = None


class CoverageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    starts_at: datetime
    ends_at: datetime


class SourceDiscountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    reference_price: Decimal
    amount: Decimal
    percentage: Decimal


class AssessmentOut(BaseModel):
    """Evidência do cálculo da 0088. `comparable_price` e `previous_price` ficam na própria oferta."""

    model_config = ConfigDict(from_attributes=True)

    reasons: list[str]
    explanation: str
    previous_low: Decimal | None
    absolute_change: Decimal | None
    percentage_change: Decimal | None
    low_difference: Decimal | None
    changed_at: datetime | None
    coverage: CoverageOut | None
    source_discount: SourceDiscountOut | None


class OfferOut(BaseModel):
    """Só o que pode ser mostrado: campanha, identificador externo e execução ficam de fora."""

    version: Literal[1] = 1
    source: str
    id: uuid.UUID
    catalog_id: str | None
    listing_id: str
    seller_id: str
    variant: str
    title: str
    category: str
    image_url: str | None
    destination: str
    currency: str
    price: Decimal
    reference_price: Decimal | None
    shipping: str
    condition: str
    available: bool
    observed_at: datetime
    expires_at: datetime
    evidence: str
    comparable_price: Decimal | None
    previous_price: Decimal | None
    assessment: AssessmentOut
    favorite: bool


class PricePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    observed_at: datetime
    price: Decimal


class OfferDetail(OfferOut):
    price_history: list[PricePointOut] | None


class OfferPage(BaseModel):
    version: Literal[1] = 1
    source: str
    items: list[OfferOut]
    next_cursor: str | None
    empty_reason: Literal["empty", "no_match"] | None


class ExpiredOfferOut(BaseModel):
    """O que ainda pode ser dito de uma oferta vencida: sem preço, condição, avaliação nem endereço."""

    model_config = ConfigDict(from_attributes=True)

    source: str
    title: str
    seller_id: str
    variant: str
    category: str
    image_url: str | None
    expires_at: datetime


class FavoriteOut(BaseModel):
    offer_id: uuid.UUID
    saved_at: datetime
    status: Literal["active", "expired", "unavailable"]
    offer: OfferOut | ExpiredOfferOut | None


class FavoritePage(BaseModel):
    version: Literal[1] = 1
    items: list[FavoriteOut]
    next_cursor: str | None
