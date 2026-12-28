"""Consulta de ofertas pela sessão do BestPrice (spec 0089), com os erros planos do contrato 0084."""

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError

from app.auth.routes import CurrentUser, SessionDep, current_user
from app.discovery import errors
from app.discovery.offer_schemas import ListQuery, OfferDetail, OfferPage
from app.discovery.offer_service import get_offer, list_offers
from app.discovery.routes import current_time
from app.discovery.settings import discovery_settings
from app.errors import ApiError

logger = logging.getLogger(__name__)


class OfferRoute(APIRoute):
    """Traduz sessão, parâmetros e banco para o corpo plano do contrato e impede cache compartilhado."""

    def get_route_handler(self) -> Callable:
        handle = super().get_route_handler()

        async def contract_response(request: Request) -> Response:
            try:
                response = await handle(request)
            except errors.DiscoveryError as error:
                response = errors.discovery_error_handler(request, error)
            except ApiError:  # só `current_user` levanta este erro aqui, sempre 401
                response = errors.discovery_error_handler(request, errors.unauthenticated())
            except RequestValidationError as error:
                field = ".".join(str(part) for part in error.errors()[0]["loc"][1:])
                response = errors.discovery_error_handler(request, errors.invalid_field(field or None))
            except SQLAlchemyError:
                logger.warning("Discovery offers storage unavailable.")
                response = errors.discovery_error_handler(request, errors.source_unavailable())
            response.headers["Cache-Control"] = "private, no-store"
            return response

        return contract_response


def released_source() -> str | None:
    return discovery_settings().visible_source


ReleasedSourceDep = Annotated[str | None, Depends(released_source)]


def visible_source(source: ReleasedSourceDep) -> str:
    if source is None:
        raise errors.disabled()
    return source


def offer_identifier(offer_id: str) -> UUID:
    try:
        identifier = UUID(offer_id)
    except ValueError:
        raise errors.offer_not_found() from None
    # `UUID` também lê chaves, `urn:` e hífens ausentes. Cada oferta tem um só endereço.
    if str(identifier) != offer_id:
        raise errors.offer_not_found()
    return identifier


# A sessão vem primeiro: quem não entrou não descobre nem se a vitrine está ligada.
router = APIRouter(
    prefix="/api/discovery/v1", tags=["discovery"], route_class=OfferRoute, dependencies=[Depends(current_user)],
)
SourceDep = Annotated[str, Depends(visible_source)]
NowDep = Annotated[datetime, Depends(current_time)]
OfferIdDep = Annotated[UUID, Depends(offer_identifier)]


@router.get("/offers", response_model=OfferPage)
def read_offers(
    query: Annotated[ListQuery, Query()], user: CurrentUser, session: SessionDep, source: SourceDep, now: NowDep,
):
    if query.min_price is not None and query.max_price is not None and query.min_price > query.max_price:
        raise errors.invalid_range()
    return list_offers(session, query, source, now, user.id)


# As dependências rodam na ordem dos parâmetros: vitrine desligada vem antes de identificador inválido.
@router.get("/offers/{offer_id}", response_model=OfferDetail)
def read_offer(user: CurrentUser, session: SessionDep, source: SourceDep, offer_id: OfferIdDep, now: NowDep):
    return get_offer(session, offer_id, source, now, user.id)
