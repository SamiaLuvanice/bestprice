"""Lista e detalhe de ofertas para quem tem sessão (specs 0089 e 0091). Só lê dados já guardados."""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy.orm import Session

from app.discovery import (
    errors,
    executions,
    favorite_queries,
    offer_queries,
    repository,
)
from app.discovery.assessment import Assessment, assess, history_allowed
from app.discovery.models import DiscoveryOffer
from app.discovery.offer_cursor import decode_cursor, encode_cursor
from app.discovery.offer_schemas import (
    AssessmentOut,
    ListQuery,
    OfferDetail,
    OfferOut,
    OfferPage,
    PricePointOut,
)
from app.discovery.service import assess_offers

MAX_HISTORY_POINTS = 100
STORED_FIELDS = (
    "source", "id", "catalog_id", "listing_id", "seller_id", "variant", "title", "category", "image_url",
    "destination", "currency", "price", "reference_price", "shipping", "condition", "available",
    "expires_at", "evidence",
)


def offer_facts(offer: DiscoveryOffer, assessment: Assessment, *, favorite: bool) -> dict[str, object]:
    return {
        **{name: getattr(offer, name) for name in STORED_FIELDS},
        "observed_at": offer.last_observed_at,
        "comparable_price": assessment.comparable_price, "previous_price": assessment.previous_price,
        "assessment": AssessmentOut.model_validate(assessment), "favorite": favorite,
    }


def _empty_reason(session: Session, source: str, now: datetime) -> Literal["empty", "no_match"]:
    """Distingue filtro sem resultado, vitrine vazia e fonte que falhou."""
    if offer_queries.any_in_force(session, source, now):
        return "no_match"
    execution = offer_queries.latest_execution(session, source)
    if execution is not None and executions.view(execution, now)["status"] == "failed":
        raise errors.source_unavailable()
    return "empty"


def list_offers(session: Session, query: ListQuery, source: str, now: datetime, user_id: uuid.UUID) -> OfferPage:
    after = decode_cursor(query.cursor, query, source) if query.cursor is not None else None
    offers, last_key = offer_queries.load_page(session, query, source, after, now)
    # Numa página seguinte vazia, as ofertas restantes venceram: não é busca sem resultado.
    empty_reason = _empty_reason(session, source, now) if not offers and after is None else None
    assessments = assess_offers(session, offers, now)
    saved = favorite_queries.saved_among(session, user_id, [offer.id for offer in offers])
    return OfferPage(
        source=source, empty_reason=empty_reason,
        items=[
            OfferOut(**offer_facts(offer, result, favorite=offer.id in saved))
            for offer, result in zip(offers, assessments, strict=True)
        ],
        next_cursor=encode_cursor(query, source, last_key) if last_key is not None else None,
    )


def get_offer(session: Session, offer_id: uuid.UUID, source: str, now: datetime, user_id: uuid.UUID) -> OfferDetail:
    offer = offer_queries.find_offer(session, source, offer_id)
    if offer is None:
        raise errors.offer_not_found()
    if offer.expires_at <= now:
        raise errors.offer_expired()
    series = repository.load_series(session, [offer.id])[offer.id] if history_allowed(offer.source) else []
    assessment = assess(offer, series, now)
    history = None
    if assessment.coverage is not None:  # os preços só saem junto da cobertura que os explica
        known = [point for point in series if point.observed_at <= offer.last_observed_at]
        history = [PricePointOut.model_validate(point) for point in known[-MAX_HISTORY_POINTS:]]
    favorite = bool(favorite_queries.saved_among(session, user_id, [offer.id]))
    return OfferDetail(**offer_facts(offer, assessment, favorite=favorite), price_history=history)
