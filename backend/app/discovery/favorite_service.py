"""Regras dos favoritos de ofertas (spec 0091). Nada aqui inicia acompanhamento, alerta ou coleta."""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.discovery import errors, favorite_queries, offer_queries
from app.discovery.models import DiscoveryOffer
from app.discovery.offer_schemas import (
    ExpiredOfferOut,
    FavoriteOut,
    FavoritePage,
    FavoritesQuery,
    OfferOut,
)
from app.discovery.offer_service import offer_facts
from app.discovery.service import assess_offers
from app.errors import ApiError
from app.products.pagination import decode_cursor, encode_cursor


def save_favorite(session: Session, user_id: uuid.UUID, offer_id: uuid.UUID, source: str, now: datetime) -> None:
    offer = offer_queries.find_offer(session, source, offer_id)
    if offer is None:
        raise errors.offer_not_found()
    if offer.expires_at <= now:
        raise errors.offer_expired()
    favorite_queries.add(session, user_id, offer_id, now)
    session.commit()


def remove_favorite(session: Session, user_id: uuid.UUID, offer_id: uuid.UUID) -> None:
    favorite_queries.remove(session, user_id, offer_id)
    session.commit()


def _position(cursor: str | None) -> favorite_queries.Position | None:
    if cursor is None:
        return None
    try:
        return decode_cursor(cursor)
    except ApiError:
        raise errors.invalid_cursor() from None


def _shown(
    offer: DiscoveryOffer | None, active: dict[uuid.UUID, OfferOut],
) -> tuple[str, OfferOut | ExpiredOfferOut | None]:
    if offer is None:
        return "unavailable", None
    if offer.id in active:
        return "active", active[offer.id]
    return "expired", ExpiredOfferOut.model_validate(offer)


def list_favorites(
    session: Session, user_id: uuid.UUID, query: FavoritesQuery, source: str | None, now: datetime,
) -> FavoritePage:
    """`source` nulo é a vitrine desligada: sobram só as referências, para a pessoa poder limpá-las."""
    rows, last = favorite_queries.load_page(session, user_id, source, _position(query.cursor), query.limit)
    in_force = [offer for _, offer in rows if offer is not None and offer.expires_at > now]
    active = {
        offer.id: OfferOut(**offer_facts(offer, assessment, favorite=True))
        for offer, assessment in zip(in_force, assess_offers(session, in_force, now), strict=True)
    }
    items = []
    for favorite, offer in rows:
        status, shown = _shown(offer, active)
        items.append(FavoriteOut(offer_id=favorite.offer_id, saved_at=favorite.saved_at, status=status, offer=shown))
    return FavoritePage(items=items, next_cursor=encode_cursor(*last) if last is not None else None)
