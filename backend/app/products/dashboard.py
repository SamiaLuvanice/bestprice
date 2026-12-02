"""Dashboard queries (spec 0065): a fixed number of bounded reads, whatever the tracking count.

Indicators and opportunities are filtered, counted and ordered in the database; only the
displayed page, the top opportunities and the latest events reach the application. The rules
are those of spec 0013 and must stay aligned with `build_card` and `alert_response`.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, Numeric, Select, and_, func, literal, select, true
from sqlalchemy.orm import Session, aliased

from app.monitoring.settings import load_monitoring_settings
from app.products.models import PriceAlert, Product, ProductEvent, TrackedProduct
from app.products.pagination import encode_cursor
from app.products.schemas import (
    DashboardResponse,
    DashboardSummary,
    ProductEventResponse,
    TrackedProductPage,
)
from app.products.service import previous_price_of, tracked_responses

PAGE_SIZE = 20
OPPORTUNITY_LIMIT = 5
UPDATE_LIMIT = 20
OPPORTUNITY_WINDOW = timedelta(hours=24)
# A drop counts when the percentage rounded half-up to two places is below zero, i.e.
# (previous - current) / previous * 100 >= 0.005  <=>  (previous - current) * 20000 >= previous.
# Compared in whole cents, without division, so the boundary is exact in NUMERIC and in the
# test dialect's floats: -0.005% counts (rounds to -0.01%), -0.004% (rounds to 0.00%) never does.
DROP_SCALE = 20000
# Order key: the drop in hundredths of a percentage point, rounded half away from zero like the
# card's ROUND_HALF_UP. Integral cents over a NUMERIC literal: exact in PostgreSQL; in SQLite a
# half-way quotient (k + 0.5) is exactly representable, so ties after rounding match the card.
HUNDREDTHS_OF_PERCENT = literal(Decimal(10000), Numeric(18, 2))


def build_dashboard(session: Session, user_id: UUID, now: datetime) -> DashboardResponse:
    owned_active = (TrackedProduct.user_id == user_id, TrackedProduct.active.is_(True))
    fresh = Product.last_price_observed_at > now - load_monitoring_settings().freshness_window
    comparable = and_(
        Product.lookup_status == "located", Product.availability == "available",
        Product.last_attempt_status == "ok", Product.current_price.is_not(None), fresh,
    )
    rows = session.scalars(
        select(TrackedProduct).where(*owned_active)
        .order_by(TrackedProduct.active_since.desc(), TrackedProduct.id.desc()).limit(PAGE_SIZE + 1)
    ).all()
    page = rows[:PAGE_SIZE]
    tracked_count, active_alert_count, target_reached_count = _alert_counts(session, owned_active, comparable)
    drop_count, opportunity_rows = _opportunities(session, owned_active, comparable, now)
    unique_rows = list({row.id: row for row in (*page, *opportunity_rows)}.values())
    cards = {card.id: card for card in tracked_responses(session, unique_rows, now)}
    return DashboardResponse(
        summary=DashboardSummary(
            tracked_count=tracked_count, price_drop_count=drop_count,
            active_alert_count=active_alert_count, target_reached_count=target_reached_count,
        ),
        opportunities=[cards[row.id] for row in opportunity_rows],
        tracked_products=TrackedProductPage(
            items=[cards[row.id] for row in page],
            next_cursor=encode_cursor(page[-1].active_since, page[-1].id) if len(rows) > PAGE_SIZE else None,
        ),
        recent_updates=_recent_updates(session, owned_active),
    )


def _alert_counts(
    session: Session, owned_active: tuple[ColumnElement[bool], ...], comparable: ColumnElement[bool],
) -> tuple[int, int, int]:
    """Active trackings, enabled alerts and alerts whose target is reached (see `alert_response`)."""
    enabled = PriceAlert.enabled.is_(True)
    reached = and_(enabled, comparable, Product.current_price <= PriceAlert.target_price)
    tracked, active_alerts, target_reached = session.execute(
        select(
            func.count(TrackedProduct.id),
            func.count(PriceAlert.id).filter(enabled),
            func.count(PriceAlert.id).filter(reached),
        )
        .select_from(TrackedProduct)
        .join(Product, Product.id == TrackedProduct.product_id)
        .outerjoin(PriceAlert, PriceAlert.tracked_product_id == TrackedProduct.id)
        .where(*owned_active)
    ).one()
    return tracked, active_alerts, target_reached


def _opportunities(
    session: Session, owned_active: tuple[ColumnElement[bool], ...], comparable: ColumnElement[bool], now: datetime,
) -> tuple[int, list[TrackedProduct]]:
    """Drop count and top opportunities: largest rounded drop, then latest change, then product ID."""
    candidates = (
        select(
            TrackedProduct.id.label("tracked_id"), Product.id.label("product_id"),
            Product.current_price.label("current"), Product.price_changed_at.label("changed_at"),
            previous_price_of(Product.id).label("previous"),
        )
        .join(Product, Product.id == TrackedProduct.product_id)
        .where(
            *owned_active, comparable,
            Product.price_changed_at >= TrackedProduct.active_since,
            Product.price_changed_at >= now - OPPORTUNITY_WINDOW,
        )
        .subquery()
    )
    previous_cents = func.round(candidates.c.previous * 100)
    drop_cents = func.round((candidates.c.previous - candidates.c.current) * 100)
    drop = and_(candidates.c.previous > 0, drop_cents * DROP_SCALE >= previous_cents)
    count = session.scalar(select(func.count()).select_from(candidates).where(drop)) or 0
    rows = session.scalars(
        select(TrackedProduct)
        .join(candidates, candidates.c.tracked_id == TrackedProduct.id)
        .where(drop)
        .order_by(
            func.round(drop_cents * HUNDREDTHS_OF_PERCENT / previous_cents).desc(),
            candidates.c.changed_at.desc(), candidates.c.product_id,
        )
        .limit(OPPORTUNITY_LIMIT)
    ).all()
    return count, list(rows)


def _recent_updates(session: Session, owned_active: tuple[ColumnElement[bool], ...]) -> list[ProductEventResponse]:
    """Latest events of the active trackings, since each one's active_since, in one query."""
    event, query = _events_of_trackings(session.get_bind().dialect.name)
    rows = session.execute(
        query.where(*owned_active).order_by(event.observed_at.desc(), event.id.desc()).limit(UPDATE_LIMIT)
    ).all()
    return [
        ProductEventResponse(
            id=event.id, tracked_product_id=tracked_id,
            type=event.type, previous_value=event.previous_value,
            current_value=event.current_value,
            currency="BRL" if event.type == "price_changed" else None,
            observed_at=event.observed_at,
        )
        for event, tracked_id in rows
    ]


def _events_of_trackings(dialect: str) -> tuple[type[ProductEvent], Select[tuple[ProductEvent, UUID]]]:
    """(event, tracking ID) pairs since active_since; the caller filters, orders and limits.

    In PostgreSQL each tracking contributes at most its own latest UPDATE_LIMIT events, read through
    the (product_id, observed_at) index, so the work is bounded by what is displayed (spec 0066).
    The global top UPDATE_LIMIT is always inside that union. SQLite (tests only) has no LATERAL and
    returns the same rows from a single global ordering.
    """
    if dialect == "postgresql":
        latest = (
            select(ProductEvent)
            .where(
                ProductEvent.product_id == TrackedProduct.product_id,
                ProductEvent.observed_at >= TrackedProduct.active_since,
            )
            .order_by(ProductEvent.observed_at.desc(), ProductEvent.id.desc())
            .limit(UPDATE_LIMIT)
            .lateral("latest_events")
        )
        event = aliased(ProductEvent, latest)
        return event, select(event, TrackedProduct.id).select_from(TrackedProduct).join(latest, true())
    return ProductEvent, (
        select(ProductEvent, TrackedProduct.id)
        .join(TrackedProduct, TrackedProduct.product_id == ProductEvent.product_id)
        .where(ProductEvent.observed_at >= TrackedProduct.active_since)
    )
