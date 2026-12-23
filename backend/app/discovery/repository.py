"""SQL da ingestão de ofertas. Nenhuma tabela do acompanhamento pessoal é lida ou escrita aqui."""

import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, select, tuple_
from sqlalchemy import update as sql_update
from sqlalchemy.orm import Session

from app.discovery.assessment import PricePoint
from app.discovery.models import (
    DiscoveryExecution,
    DiscoveryOffer,
    DiscoveryPriceObservation,
    DiscoveryRun,
    DiscoveryRunItem,
)
from app.discovery.rules import Current, Key, OfferUpdate, Outcome, Point

# Lock consultivo único de escrita da descoberta: lotes e retenção nunca rodam ao mesmo tempo.
WRITE_LOCK_KEY = 8_620_002
OFFER_FIELDS = (
    "external_id", "campaign_id", "catalog_id", "title", "category", "image_url", "destination",
    "currency", "shipping", "condition", "available", "evidence",
)


def find_run(session: Session, source: str, run_id: str) -> DiscoveryRun | None:
    return session.scalar(select(DiscoveryRun).where(DiscoveryRun.source == source, DiscoveryRun.run_id == run_id))


def run_items(session: Session, run: DiscoveryRun) -> list[DiscoveryRunItem]:
    return list(session.scalars(
        select(DiscoveryRunItem).where(DiscoveryRunItem.run_id == run.id).order_by(DiscoveryRunItem.position),
    ))


def load_offers(session: Session, source: str, keys: Sequence[Key]) -> dict[Key, DiscoveryOffer]:
    if not keys:
        return {}
    rows = session.scalars(select(DiscoveryOffer).where(
        DiscoveryOffer.source == source,
        tuple_(DiscoveryOffer.listing_id, DiscoveryOffer.seller_id, DiscoveryOffer.variant).in_(list(keys)),
    ))
    return {(offer.listing_id, offer.seller_id, offer.variant): offer for offer in rows}


def current_state(session: Session, offers: dict[Key, DiscoveryOffer]) -> dict[Key, Current]:
    """Última observação aceita e último preço da série de cada oferta já guardada."""
    if not offers:
        return {}
    ids = {offer.id: key for key, offer in offers.items()}
    latest_price: dict[Key, Decimal] = {}
    rows = session.execute(
        select(DiscoveryPriceObservation.offer_id, DiscoveryPriceObservation.price)
        .where(DiscoveryPriceObservation.offer_id.in_(list(ids)))
        .order_by(DiscoveryPriceObservation.offer_id, DiscoveryPriceObservation.observed_at),
    )
    for offer_id, price in rows:
        latest_price[ids[offer_id]] = price  # a última linha de cada oferta vence
    return {
        key: Current(observed_at=offer.last_observed_at, series_price=latest_price.get(key))
        for key, offer in offers.items()
    }


def load_series(session: Session, offer_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[PricePoint]]:
    """Série comparável de cada oferta, da observação mais antiga à mais recente."""
    series: dict[uuid.UUID, list[PricePoint]] = {offer_id: [] for offer_id in offer_ids}
    if not series:
        return series
    rows = session.execute(
        select(
            DiscoveryPriceObservation.offer_id, DiscoveryPriceObservation.observed_at, DiscoveryPriceObservation.price,
        )
        .where(DiscoveryPriceObservation.offer_id.in_(list(series)))
        .order_by(DiscoveryPriceObservation.offer_id, DiscoveryPriceObservation.observed_at),
    )
    for offer_id, observed_at, price in rows:
        series[offer_id].append(PricePoint(observed_at, price))
    return series


def save_offers(
    session: Session, source: str, run: DiscoveryRun,
    updates: dict[Key, OfferUpdate], existing: dict[Key, DiscoveryOffer],
) -> dict[Key, DiscoveryOffer]:
    saved: dict[Key, DiscoveryOffer] = {}
    for key, update in updates.items():
        entry = update.entry
        facts = {name: getattr(entry, name) for name in OFFER_FIELDS}
        facts.update(
            price=entry.price_amount, reference_price=entry.reference_amount,
            expires_at=entry.expires_instant, last_observed_at=entry.observed_instant, last_run_id=run.id,
        )
        offer = existing.get(key)
        if offer is None:
            offer = DiscoveryOffer(
                source=source, listing_id=key[0], seller_id=key[1], variant=key[2],
                first_observed_at=update.first_observed_at, **facts,
            )
            session.add(offer)
        else:
            for name, value in facts.items():
                setattr(offer, name, value)
        if update.changed:
            offer.last_changed_at = update.last_change_at
        saved[key] = offer
    session.flush()
    return saved


def save_points(session: Session, run: DiscoveryRun, offers: dict[Key, DiscoveryOffer], points: list[Point]) -> None:
    session.add_all(
        DiscoveryPriceObservation(
            offer_id=offers[point.key].id, run_id=run.id, price=point.price,
            observed_at=point.observed_at, reason=point.reason,
        )
        for point in points
    )


def save_items(
    session: Session, run: DiscoveryRun, outcomes: list[Outcome], offer_ids: dict[int, object],
) -> None:
    session.add_all(
        DiscoveryRunItem(
            run_id=run.id, position=outcome.index, external_id=outcome.external_id,
            reason=outcome.reason, offer_id=offer_ids.get(outcome.index),
        )
        for outcome in outcomes
    )


def find_execution(session: Session, execution_id: str) -> DiscoveryExecution | None:
    return session.scalar(select(DiscoveryExecution).where(DiscoveryExecution.execution_id == execution_id))


def update_execution(session: Session, execution_id: str, attempt: int, values: dict[str, object]) -> bool:
    """Falso quando a tentativa informada já não é a atual, e então nada foi escrito."""
    result = session.execute(
        sql_update(DiscoveryExecution)
        .where(DiscoveryExecution.execution_id == execution_id, DiscoveryExecution.attempt == attempt)
        .values(**values),
    )
    return bool(result.rowcount)


def purge_expired_discovery(session: Session, now: datetime, retention: timedelta) -> tuple[int, int]:
    """Apaga ofertas vencidas e execuções além da retenção (limite inclusivo). Não confirma.

    Observações e itens saem em cascata no banco. Só tabelas desta funcionalidade são tocadas.
    """
    session.execute(select(func.pg_advisory_xact_lock(WRITE_LOCK_KEY)))
    cutoff = now - retention
    offers = session.execute(delete(DiscoveryOffer).where(DiscoveryOffer.expires_at <= cutoff)).rowcount or 0
    runs = session.execute(delete(DiscoveryRun).where(DiscoveryRun.received_at <= cutoff)).rowcount or 0
    session.execute(delete(DiscoveryExecution).where(DiscoveryExecution.started_at <= cutoff))
    return offers, runs
