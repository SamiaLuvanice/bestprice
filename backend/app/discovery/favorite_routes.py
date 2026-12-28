"""Rotas dos favoritos de ofertas (spec 0091), com a sessão e os erros planos da consulta de ofertas."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.auth.routes import CurrentUser, SessionDep, current_user
from app.discovery.favorite_service import (
    list_favorites,
    remove_favorite,
    save_favorite,
)
from app.discovery.offer_routes import (
    NowDep,
    OfferIdDep,
    OfferRoute,
    ReleasedSourceDep,
    SourceDep,
)
from app.discovery.offer_schemas import FavoritePage, FavoritesQuery

router = APIRouter(
    prefix="/api/discovery/v1/favorites", tags=["discovery"], route_class=OfferRoute, dependencies=[Depends(current_user)],
)


# Listar e remover não exigem a vitrine ligada: a pessoa precisa poder limpar o que restou.
@router.get("", response_model=FavoritePage)
def read_favorites(
    query: Annotated[FavoritesQuery, Query()], user: CurrentUser, session: SessionDep, source: ReleasedSourceDep, now: NowDep,
):
    return list_favorites(session, user.id, query, source, now)


@router.put("/{offer_id}", status_code=204)
def put_favorite(user: CurrentUser, session: SessionDep, source: SourceDep, offer_id: OfferIdDep, now: NowDep) -> None:
    save_favorite(session, user.id, offer_id, source, now)


@router.delete("/{offer_id}", status_code=204)
def delete_favorite(offer_id: OfferIdDep, user: CurrentUser, session: SessionDep) -> None:
    remove_favorite(session, user.id, offer_id)
