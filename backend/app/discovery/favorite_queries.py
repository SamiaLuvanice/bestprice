"""SQL dos favoritos de ofertas (spec 0091). Toda consulta é limitada a uma conta."""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.discovery.favorite_models import OfferFavorite
from app.discovery.models import DiscoveryOffer

type Position = tuple[datetime, uuid.UUID]


def add(session: Session, user_id: uuid.UUID, offer_id: uuid.UUID, now: datetime) -> None:
    """A chave primária garante um só favorito, também em pedidos simultâneos. Não confirma."""
    session.execute(
        insert(OfferFavorite).values(user_id=user_id, offer_id=offer_id, saved_at=now).on_conflict_do_nothing(),
    )


def remove(session: Session, user_id: uuid.UUID, offer_id: uuid.UUID) -> None:
    session.execute(delete(OfferFavorite).where(OfferFavorite.user_id == user_id, OfferFavorite.offer_id == offer_id))


def saved_among(session: Session, user_id: uuid.UUID, offer_ids: Sequence[uuid.UUID]) -> set[uuid.UUID]:
    """Quais destas ofertas a conta salvou, em uma só consulta."""
    if not offer_ids:
        return set()
    return set(session.scalars(
        select(OfferFavorite.offer_id).where(OfferFavorite.user_id == user_id, OfferFavorite.offer_id.in_(offer_ids)),
    ))


def load_page(
    session: Session, user_id: uuid.UUID, source: str | None, after: Position | None, limit: int,
) -> tuple[list[tuple[OfferFavorite, DiscoveryOffer | None]], Position | None]:
    """Uma página, da mais recente à mais antiga, e a posição da última linha se houver mais.

    A oferta é nula quando foi apagada ou não é da fonte liberada. Sem fonte, nenhuma é lida.
    """
    statement = (
        select(OfferFavorite, DiscoveryOffer)
        .outerjoin(DiscoveryOffer, and_(DiscoveryOffer.id == OfferFavorite.offer_id, DiscoveryOffer.source == source))
        .where(OfferFavorite.user_id == user_id)
        .order_by(OfferFavorite.saved_at.desc(), OfferFavorite.offer_id)
    )
    if after is not None:
        saved_at, offer_id = after
        statement = statement.where(or_(
            OfferFavorite.saved_at < saved_at,
            and_(OfferFavorite.saved_at == saved_at, OfferFavorite.offer_id > offer_id),
        ))
    rows = [(favorite, offer) for favorite, offer in session.execute(statement.limit(limit + 1))]
    page = rows[:limit]
    last = page[-1][0] if len(rows) > limit else None
    return page, (last.saved_at, last.offer_id) if last is not None else None
