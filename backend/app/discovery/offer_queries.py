"""SQL da consulta de ofertas (spec 0089). Só lê, e sempre dentro de uma fonte."""

import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import (
    ColumnElement,
    Numeric,
    Select,
    and_,
    case,
    exists,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Session, aliased

from app.discovery import assessment
from app.discovery.models import (
    DiscoveryExecution,
    DiscoveryOffer,
    DiscoveryPriceObservation,
)
from app.discovery.offer_cursor import Key
from app.discovery.offer_schemas import ListQuery


class Order(NamedTuple):
    column: ColumnElement
    descending: bool = False


def _in_force(source: str, now: datetime) -> ColumnElement[bool]:
    return and_(DiscoveryOffer.source == source, DiscoveryOffer.expires_at > now)


def _comparable() -> ColumnElement[bool]:
    """Mesmas exclusões da avaliação da 0088, fora a validade."""
    return and_(
        DiscoveryOffer.condition == "none", DiscoveryOffer.available, DiscoveryOffer.shipping != "unknown",
        DiscoveryOffer.currency == "BRL", DiscoveryOffer.listing_id.is_distinct_from(DiscoveryOffer.catalog_id),
    )


def _opportunities(statement: Select) -> tuple[Select, list[Order]]:
    """Ordem de `rank_opportunities` calculada no banco, para não carregar todas as ofertas.

    O último preço diferente do atual separa a base da sequência final do preço atual. Sem ponto
    depois dele, a série não termina no preço da oferta e não é confiável.
    """
    earlier, point = aliased(DiscoveryPriceObservation), aliased(DiscoveryPriceObservation)
    previous = (
        select(earlier.price, earlier.observed_at)
        .where(
            earlier.offer_id == DiscoveryOffer.id, earlier.price != DiscoveryOffer.price,
            earlier.observed_at <= DiscoveryOffer.last_observed_at,
        )
        .order_by(earlier.observed_at.desc()).limit(1)
        .correlate(DiscoveryOffer).lateral("previous")
    )
    series = (
        select(
            func.min(point.price).filter(point.observed_at <= previous.c.observed_at).label("low"),
            func.min(point.observed_at).filter(point.observed_at > previous.c.observed_at).label("changed_at"),
        )
        .where(point.offer_id == DiscoveryOffer.id, point.observed_at <= DiscoveryOffer.last_observed_at)
        .correlate(DiscoveryOffer, previous).lateral("series")
    )
    change = DiscoveryOffer.price - previous.c.price
    # NUMERIC arredonda metade para longe do zero, como o ROUND_HALF_UP da avaliação.
    percentage = func.round(change * 100 / previous.c.price, 2, type_=Numeric(12, 2))
    statement = statement.join(previous, change < 0).join(series, series.c.changed_at.is_not(None)).where(
        DiscoveryOffer.source.in_(assessment.HISTORY_SOURCES),
    )
    return statement, [
        Order(case((DiscoveryOffer.price < series.c.low, 0), else_=1)), Order(percentage),
        Order(series.c.changed_at, descending=True),
    ]


def _ordered(statement: Select, sort: str) -> tuple[Select, list[Order]]:
    if sort == "opportunity":
        statement, orders = _opportunities(statement)
    elif sort == "recent":
        orders = [Order(DiscoveryOffer.last_observed_at, descending=True)]
    else:
        orders = [Order(DiscoveryOffer.price, descending=sort == "price_desc")]
    return statement, [*orders, Order(DiscoveryOffer.id)]


def _after(orders: Sequence[Order], key: Key) -> ColumnElement[bool]:
    """Linhas depois de `key`. As direções são mistas, então não cabe numa comparação de tuplas."""
    pairs = list(zip(orders, key, strict=True))
    return or_(*(
        and_(
            *(order.column == value for order, value in pairs[:index]),
            pairs[index][0].column < pairs[index][1] if pairs[index][0].descending
            else pairs[index][0].column > pairs[index][1],
        )
        for index in range(len(pairs))
    ))


def _filtered(statement: Select, query: ListQuery) -> Select:
    if query.q is not None:
        statement = statement.where(DiscoveryOffer.title.icontains(query.q, autoescape=True))
    if query.category is not None:
        statement = statement.where(DiscoveryOffer.category == query.category)
    if query.min_price is not None:
        statement = statement.where(DiscoveryOffer.price >= query.min_price)
    if query.max_price is not None:
        statement = statement.where(DiscoveryOffer.price <= query.max_price)
    if query.sort != "recent" or query.min_price is not None or query.max_price is not None:
        statement = statement.where(_comparable())
    return statement


def load_page(
    session: Session, query: ListQuery, source: str, after: Key | None, now: datetime,
) -> tuple[list[DiscoveryOffer], Key | None]:
    """Uma página e a chave da última linha, que é nula quando não há mais nada."""
    statement = _filtered(select(DiscoveryOffer).where(_in_force(source, now)), query)
    statement, orders = _ordered(statement, query.sort)
    if after is not None:
        statement = statement.where(_after(orders, after))
    statement = statement.add_columns(*(order.column for order in orders)).order_by(
        *(order.column.desc() if order.descending else order.column.asc() for order in orders),
    )
    rows = session.execute(statement.limit(query.limit + 1)).all()
    page = rows[:query.limit]
    more = len(rows) > query.limit
    return [row[0] for row in page], tuple(page[-1][1:]) if more else None


def any_in_force(session: Session, source: str, now: datetime) -> bool:
    return bool(session.scalar(select(exists().where(_in_force(source, now)))))


def latest_execution(session: Session, source: str) -> DiscoveryExecution | None:
    return session.scalar(
        select(DiscoveryExecution).where(DiscoveryExecution.source == source)
        .order_by(DiscoveryExecution.window_start.desc()).limit(1),
    )


def find_offer(session: Session, source: str, offer_id: uuid.UUID) -> DiscoveryOffer | None:
    return session.scalar(
        select(DiscoveryOffer).where(DiscoveryOffer.id == offer_id, DiscoveryOffer.source == source),
    )
