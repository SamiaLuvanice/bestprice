import asyncio
import threading
from collections.abc import AsyncIterator, Callable
from functools import wraps
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.auth.routes import ClockDep as SessionClockDep
from app.auth.routes import SessionDep, current_user
from app.db import create_database_engine
from app.errors import ApiError
from app.products.models import User
from app.research import repository as repo
from app.research import service
from app.research.models import Comparison, Conversation
from app.research.provider import GeminiProvider, get_provider
from app.research.schemas import (
    AnalysisInput,
    ChatInput,
    ChatOutput,
    ComparisonInput,
    ComparisonOutput,
    ComparisonUpdate,
    ConversationOutput,
    ResearchPage,
)
from app.research.serialization import comparison_output, conversation_output
from app.research.settings import MODEL, ai_settings
from app.research.streaming import PING, Delta, Reset, sse_event

router = APIRouter(prefix="/api", tags=["research"])


def database_guard(function):
    @wraps(function)
    def guarded(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except SQLAlchemyError as error:
            raise ApiError(503, "research_unavailable", "Não foi possível acessar suas pesquisas. Tente novamente.") from error
    return guarded


def research_user(request: Request, session: SessionDep, clock: SessionClockDep) -> User:
    try:
        return current_user(request, session, clock)
    except SQLAlchemyError as error:
        raise ApiError(503, "research_unavailable", "Não foi possível acessar suas pesquisas. Tente novamente.") from error


def producer_sessions() -> Callable[[], Session]:
    """Sessions for the stream producer thread: independent of the request's session."""
    return lambda: Session(create_database_engine())


ResearchUser = Annotated[User, Depends(research_user)]
ProviderDep = Annotated[GeminiProvider, Depends(get_provider)]
ClockDep = Annotated[service.Clock, Depends(service.get_clock)]


@router.get("/ai/capabilities")
def capabilities(_user: ResearchUser) -> dict:
    return {
        "enabled": ai_settings().available, "provider": "google", "model": MODEL,
        "retention_days": 90, "max_message_chars": 2000, "user_daily_limit": 20,
        "web_search": ai_settings().web_search_enabled,
    }


@router.post("/ai/chat", response_model=ChatOutput)
@database_guard
def chat(payload: ChatInput, user: ResearchUser, session: SessionDep, provider: ProviderDep, clock: ClockDep):
    return service.send_chat(session, user.id, payload, provider, clock)


PING_SECONDS = 15.0
# Safety net if the producer ever dies without a final event: never longer than the attempt window.
STREAM_MAX_SECONDS = 90.0
# One producer thread per stream: cap them so a burst cannot exhaust the process.
MAX_CONCURRENT_STREAMS = 8
STREAM_SLOTS = threading.BoundedSemaphore(MAX_CONCURRENT_STREAMS)
BUSY_ERROR = ("ai_unavailable", "Assistente indisponível no momento. Tente novamente em instantes.")
TIMEOUT_EVENT = ("ai_timeout", "A resposta demorou demais. Tente novamente.")
UNSTARTED_ERROR = ("ai_unavailable", "Assistente indisponível no momento.")
STREAM_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}
ProducerSessionsDep = Annotated[Callable[[], Session], Depends(producer_sessions)]


@database_guard
def reserve_stream(
    session: Session, owner_id: UUID, payload: ChatInput, provider: GeminiProvider, clock: service.Clock,
    slots: threading.BoundedSemaphore,
):
    """Reserve (or replay) the attempt; a new attempt also takes a producer slot.

    A replay never needs a slot, so it gets today's answer even with a full server (rule 8).
    Busy is checked before the reservation: a full server spends neither quota nor an attempt.
    """
    holds_slot = False
    try:
        if repo.request_by_id(session, owner_id, payload.request_id) is None:
            if not slots.acquire(blocking=False):
                raise ApiError(503, *BUSY_ERROR)
            holds_slot = True
        attempt, replay, history = service.start_chat(session, owner_id, payload, provider, clock)
        attempt_id = attempt.id if replay is None else None
    except BaseException:
        if holds_slot:
            slots.release()
        raise
    finally:
        # The producer has its own session: give this connection back before the stream starts.
        session.close()
    if replay is not None and holds_slot:
        slots.release()  # Someone else reserved the same request_id in the meantime.
    return attempt_id, replay, history


def start_producer(target: Callable[[], None]) -> None:
    threading.Thread(target=target, name="ai-chat-stream", daemon=True).start()


def fail_unstarted(make_session: Callable[[], Session], attempt_id: UUID) -> None:
    with make_session() as session:
        service.record_failure(session, attempt_id, ApiError(503, *UNSTARTED_ERROR))


@router.post("/ai/chat/stream", response_model=None, responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(
    payload: ChatInput, user: ResearchUser, session: SessionDep, provider: ProviderDep, clock: ClockDep,
    sessions: ProducerSessionsDep,
) -> StreamingResponse:
    """Same body as /ai/chat; errors before the stream keep the JSON contract (spec 0068)."""
    # Shielded: once reserved (attempt processing, quota spent) the producer must start even if
    # the request is cancelled meanwhile, or the attempt would be orphaned. asyncio.shield also
    # holds against a plain Task.cancel(), which anyio.CancelScope(shield=True) does not stop
    # while a worker thread is being awaited.
    opening = asyncio.ensure_future(open_stream(payload, user.id, session, provider, clock, sessions))
    opening.add_done_callback(lambda task: task.cancelled() or task.exception())  # Never "unretrieved".
    return await asyncio.shield(opening)


async def open_stream(
    payload: ChatInput, owner_id: UUID, session: Session, provider: GeminiProvider, clock: service.Clock,
    sessions: Callable[[], Session],
) -> StreamingResponse:
    slots = STREAM_SLOTS
    attempt_id, replay, history = await run_in_threadpool(
        reserve_stream, session, owner_id, payload, provider, clock, slots,
    )
    if replay is not None:
        return event_response(iter([sse_event("done", replay)]))
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()

    def publish(event) -> None:
        try:
            loop.call_soon_threadsafe(queue.put_nowait, event)
        except RuntimeError:
            pass  # The request's loop is gone: keep generating and saving anyway.

    def produce() -> None:
        try:
            service.run_chat_stream(sessions, attempt_id, payload, history, provider, clock, publish)
        finally:
            slots.release()

    try:
        start_producer(produce)
    except Exception as exc:
        slots.release()
        await run_in_threadpool(fail_unstarted, sessions, attempt_id)
        raise ApiError(503, *UNSTARTED_ERROR) from exc
    return event_response(drain(queue))


def event_response(body) -> StreamingResponse:
    return StreamingResponse(body, media_type="text/event-stream", headers=STREAM_HEADERS)


async def drain(queue: asyncio.Queue) -> AsyncIterator[bytes]:
    """Relay producer events; a dropped client cancels only this reader, never the producer."""
    loop = asyncio.get_running_loop()
    end = loop.time() + STREAM_MAX_SECONDS
    while (remaining := end - loop.time()) > 0:
        try:
            event = await asyncio.wait_for(queue.get(), min(PING_SECONDS, remaining))
        except TimeoutError:
            yield PING
            continue
        yield encode(event)
        if isinstance(event, dict | ApiError):
            return
    yield encode(ApiError(504, *TIMEOUT_EVENT))


def encode(event) -> bytes:
    if isinstance(event, Delta):
        return sse_event("delta", {"text": event.text})
    if isinstance(event, Reset):
        return sse_event("reset", {})
    if isinstance(event, ApiError):
        return sse_event("error", {"error": {
            "status": event.status_code, "code": event.code, "message": event.message,
            "retry_after_seconds": event.retry_after_seconds,
        }})
    return sse_event("done", event)


@router.get("/ai/conversations/{resource_id}", response_model=ConversationOutput)
@database_guard
def get_conversation(resource_id: UUID, user: ResearchUser, session: SessionDep, clock: ClockDep):
    resource = repo.owned(session, Conversation, resource_id, user.id, clock())
    return conversation_output(session, resource)


@router.delete("/ai/conversations/{resource_id}", status_code=204)
@database_guard
def delete_conversation(resource_id: UUID, user: ResearchUser, session: SessionDep, clock: ClockDep):
    repo.delete_research(session, Conversation, resource_id, user.id, clock())
    session.commit()
    return Response(status_code=204)


@router.post("/comparisons", status_code=201, response_model=ComparisonOutput)
@database_guard
def create_comparison(payload: ComparisonInput, user: ResearchUser, session: SessionDep, clock: ClockDep):
    return comparison_output(service.create_comparison(session, user.id, payload, clock()))


@router.get("/comparisons/{resource_id}", response_model=ComparisonOutput)
@database_guard
def get_comparison(resource_id: UUID, user: ResearchUser, session: SessionDep, clock: ClockDep):
    return comparison_output(repo.owned(session, Comparison, resource_id, user.id, clock()))


@router.put("/comparisons/{resource_id}", response_model=ComparisonOutput)
@database_guard
def update_comparison(resource_id: UUID, payload: ComparisonUpdate, user: ResearchUser, session: SessionDep, clock: ClockDep):
    return comparison_output(service.update_comparison(session, user.id, resource_id, payload, clock()))


@router.post("/comparisons/{resource_id}/analyze", response_model=ComparisonOutput)
@database_guard
def analyze_comparison(resource_id: UUID, payload: AnalysisInput, user: ResearchUser, session: SessionDep, provider: ProviderDep, clock: ClockDep):
    return service.analyze_comparison(session, user.id, resource_id, payload, provider, clock)


@router.delete("/comparisons/{resource_id}", status_code=204)
@database_guard
def delete_comparison(resource_id: UUID, user: ResearchUser, session: SessionDep, clock: ClockDep):
    repo.delete_research(session, Comparison, resource_id, user.id, clock())
    session.commit()
    return Response(status_code=204)


@router.get("/research", response_model=ResearchPage)
@database_guard
def list_research(
    user: ResearchUser, session: SessionDep, clock: ClockDep,
    kind: Literal["all", "conversation", "comparison"] = "all",
    q: str = Query(default="", max_length=100), offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    return repo.research_page(session, user.id, clock(), kind, q.strip(), offset, limit)
