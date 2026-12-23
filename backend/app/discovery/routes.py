"""Entrada interna de lotes de ofertas (contrato 0084). Autorização exclusiva de serviço."""

import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.sessions import SESSION_COOKIE
from app.db import create_database_engine, get_session
from app.discovery import errors, executions, limiter, service
from app.discovery.schemas import (
    MAX_BODY_BYTES,
    SUPPORTED_VERSION,
    Batch,
    ExecutionRequest,
    parse_instant,
)
from app.discovery.settings import DiscoverySettings, discovery_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/internal/discovery/v1", tags=["discovery-internal"])

CLOCK_TOLERANCE = timedelta(minutes=5)


def current_time() -> datetime:
    return datetime.now(UTC)


def get_runner() -> executions.Runner:
    return executions.Runner(lambda: Session(create_database_engine()), current_time)


def authorize_service(request: Request, settings: DiscoverySettings) -> None:
    header = request.headers.get("authorization", "")
    scheme, _, presented = header.partition(" ")
    if scheme.lower() != "bearer" or not presented.strip():
        # Uma pessoa logada, mas sem a credencial de serviço, é autenticada sem permissão.
        raise errors.forbidden() if request.cookies.get(SESSION_COOKIE) else errors.unauthenticated()
    if not hmac.compare_digest(presented.strip().encode("utf-8"), settings.service_token.encode("utf-8")):
        raise errors.forbidden()


def authorized_settings(request: Request) -> DiscoverySettings:
    """Primeiras recusas do contrato, antes do limite de pedidos: desligada e sem credencial."""
    settings = discovery_settings()
    if not settings.enabled:
        raise errors.disabled()
    authorize_service(request, settings)
    return settings


async def read_limited_body(request: Request) -> bytes:
    """Lê o corpo contando os bytes recebidos; o cabeçalho Content-Length sozinho não basta."""
    declared = request.headers.get("content-length", "")
    if declared.isascii() and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise errors.payload_too_large(MAX_BODY_BYTES)
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            raise errors.payload_too_large(MAX_BODY_BYTES)
    return bytes(body)


def _parse[Body: BaseModel](raw: bytes, model: type[Body]) -> tuple[Body, dict]:
    try:
        document = json.loads(raw.decode("utf-8"))  # só UTF-8 puro, como diz o contrato (sem BOM nem UTF-16)
    except (ValueError, RecursionError):  # inclui UnicodeDecodeError, JSONDecodeError e aninhamento absurdo
        raise errors.invalid_json() from None
    if not isinstance(document, dict):
        raise errors.invalid_field(None)
    version = document.get("version")
    if type(version) is int and version != SUPPORTED_VERSION:  # `type` exclui True, que também é int
        raise errors.unsupported_version()
    try:
        return model.model_validate(document), document
    except ValidationError as error:
        location = error.errors()[0]["loc"]
        raise errors.invalid_field(".".join(str(part) for part in location) or None) from None


def parse_batch(raw: bytes) -> tuple[Batch, dict]:
    return _parse(raw, Batch)


def parse_window(raw: bytes, now: datetime, retention: timedelta) -> tuple[str, datetime]:
    request, _ = _parse(raw, ExecutionRequest)
    window = parse_instant(request.window)
    # Além da retenção a execução original já pode ter sido apagada, e a chave não protegeria mais.
    if not now - retention <= window <= now + CLOCK_TOLERANCE:
        raise errors.invalid_field("window")
    return request.source, window


def _check_rate_limit(session: Session, now: datetime, settings: DiscoverySettings) -> None:
    limiter.check_and_record(session, now, settings.rate_limit_per_minute)


def _store(session: Session, batch: Batch, digest: str, now: datetime) -> dict:
    return service.receive_batch(session, batch, digest, now)


@router.post("/batches")
async def post_batch(
    request: Request,
    session: Annotated[Session, Depends(get_session, scope="function")],
    now: Annotated[datetime, Depends(current_time)],
) -> JSONResponse:
    settings = authorized_settings(request)
    try:
        await run_in_threadpool(_check_rate_limit, session, now, settings)
        batch, document = parse_batch(await read_limited_body(request))
        if not settings.synthetic_allowed:
            raise errors.synthetic_forbidden()
        digest = service.content_hash(document)
        return JSONResponse(await run_in_threadpool(_store, session, batch, digest, now))
    except SQLAlchemyError:
        session.rollback()
        logger.warning("Discovery batch storage unavailable.")
        raise errors.source_unavailable() from None


@router.post("/executions")
async def post_execution(
    request: Request,
    background: BackgroundTasks,
    session: Annotated[Session, Depends(get_session, scope="function")],
    now: Annotated[datetime, Depends(current_time)],
    runner: Annotated[executions.Runner, Depends(get_runner)],
) -> JSONResponse:
    settings = authorized_settings(request)
    try:
        await run_in_threadpool(_check_rate_limit, session, now, settings)
        source, window = parse_window(await read_limited_body(request), now, settings.retention)
        if not settings.synthetic_allowed:
            raise errors.synthetic_forbidden()
        body, pending = await run_in_threadpool(executions.begin, session, source, window, now)
    except SQLAlchemyError:
        session.rollback()
        logger.warning("Discovery execution storage unavailable.")
        raise errors.source_unavailable() from None
    if pending:
        background.add_task(runner, body["execution_id"], body["attempt"], settings.synthetic_dir)
    return JSONResponse(body, status_code=202 if body["status"] == "running" else 200)


@router.get("/executions/{execution_id}")
def get_execution(
    execution_id: str,
    request: Request,
    session: Annotated[Session, Depends(get_session, scope="function")],
    now: Annotated[datetime, Depends(current_time)],
) -> JSONResponse:
    settings = authorized_settings(request)
    try:
        _check_rate_limit(session, now, settings)
        if not settings.synthetic_allowed:
            raise errors.synthetic_forbidden()
        return JSONResponse(executions.find(session, execution_id, now))
    except SQLAlchemyError:
        session.rollback()
        logger.warning("Discovery execution storage unavailable.")
        raise errors.source_unavailable() from None
