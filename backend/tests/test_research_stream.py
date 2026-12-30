"""POST /api/ai/chat/stream (spec 0068): SSE contract, replay, failures and resources."""

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
import uvicorn
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

from app.db import Base, get_session
from app.errors import ApiError
from app.main import app
from app.products.models import User
from app.research import models  # noqa: F401
from app.research.models import AIRequest, AIUsage, Conversation, Message
from app.research.provider import Delta, Generation, Reset, get_provider
from app.research.routes import (
    chat_logger,
    producer_sessions,
    research_user,
    stream_user,
)
from app.research.service import fingerprint, get_clock
from app.research.streaming import Progress

GENERATING = ("progress", {"stage": "generating"})
VERIFYING = ("progress", {"stage": "verifying"})

SEARCHED = {
    "status": "searched",
    "sources": [{"title": "Loja X", "url": "https://loja.example/notebook"}],
    "search_suggestions_html": "<style>.c{}</style><div class=\"c\">notebook</div>",
}


class StreamProvider:
    """Provider double at the stream boundary. Callables in `events` run in the producer thread."""

    def __init__(self):
        self.calls = 0
        self.events = [Delta("Olá, "), Delta("mundo."), Generation("Olá, mundo.", None)]

    def ensure_available(self):
        pass

    def stream_chat(self, history):
        self.calls += 1
        for event in self.events:
            if isinstance(event, BaseException):
                raise event
            if callable(event):
                event()
                continue
            yield event

    def generate_chat(self, history):
        return [event for event in self.stream_chat(history) if isinstance(event, Generation)][-1]


@pytest.fixture
def clock():
    return [datetime(2026, 12, 3, 12, tzinfo=UTC)]


@pytest.fixture
def provider():
    return StreamProvider()


def install(engine, owner_id, clock, provider):
    def sessions():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = sessions
    app.dependency_overrides[producer_sessions] = lambda: lambda: Session(engine)
    app.dependency_overrides[research_user] = lambda: User(id=owner_id, email="stream@example.com", password_hash="unused")
    app.dependency_overrides[stream_user] = app.dependency_overrides[research_user]
    app.dependency_overrides[get_clock] = lambda: lambda: clock[0]
    app.dependency_overrides[get_provider] = lambda: provider


@pytest.fixture
def stream_env(tmp_path, clock, provider):
    # File-backed SQLite: the producer thread and the request use separate connections.
    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'stream.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    owner_id = uuid4()
    with Session(engine) as session:
        session.add(User(id=owner_id, email="stream@example.com", password_hash="unused"))
        session.commit()
    install(engine, owner_id, clock, provider)
    try:
        yield TestClient(app), owner_id, engine
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def chat_payload(conversation_id=None, request_id=None, message="Um notebook para estudar"):
    return {"conversation_id": conversation_id, "request_id": str(request_id or uuid4()), "message": message}


def parse_events(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.replace("\r\n", "\n").split("\n\n"):
        lines = [line for line in block.split("\n") if line and not line.startswith(":")]
        if not lines:
            continue
        name = next(line[7:] for line in lines if line.startswith("event: "))
        data = "\n".join(line[6:] for line in lines if line.startswith("data: "))
        events.append((name, json.loads(data)))
    return events


def post_stream(client, payload):
    response = client.post("/api/ai/chat/stream", json=payload)
    return response, parse_events(response.text) if response.headers["content-type"].startswith("text/event-stream") else None


# --- B4: contract ---------------------------------------------------------------------------


def test_stream_sends_checked_answer_then_done_equal_to_saved_conversation(stream_env, provider) -> None:
    client, _, _ = stream_env
    response, events = post_stream(client, chat_payload(message="Quanto custa?"))
    assert response.status_code == 200
    assert events[:2] == [GENERATING, VERIFYING]
    assert [name for name, _ in events[2:]] == ["delta", "done"]
    assert [data for name, data in events if name == "delta"] == [{"text": "Olá, mundo."}]
    done = events[-1][1]
    assert set(done) == {"conversation_id", "request_id", "user_message", "assistant_message", "expires_at"}
    assert done["assistant_message"]["content"] == "Olá, mundo."
    detail = client.get(f"/api/ai/conversations/{done['conversation_id']}").json()
    assert detail["messages"] == [done["user_message"], done["assistant_message"]]
    assert provider.calls == 1


def test_fixed_answer_uses_the_same_stream_without_the_model(stream_env, provider) -> None:
    client, _, engine = stream_env
    payload = chat_payload(message="A IA pode comprar o produto para mim?")
    _, events = post_stream(client, payload)
    assert [name for name, _ in events] == ["progress", "progress", "delta", "done"]
    assert "não faço compras" in events[-1][1]["assistant_message"]["content"]
    assert post_stream(client, payload)[1] == [events[-1]]
    assert provider.calls == 0
    with Session(engine) as session:
        assert session.scalar(select(AIUsage)) is None


def test_false_action_ends_the_stream_with_an_error(stream_env, provider) -> None:
    client, _, engine = stream_env
    provider.events = [Generation("Já criei o alerta para você.", None)]
    _, events = post_stream(client, chat_payload())
    assert events[-1][0] == "error"
    assert events[-1][1]["error"]["code"] == "ai_guardrail_blocked"
    with Session(engine) as session:
        assert session.scalar(select(Message)) is None


def test_stream_headers_disable_cache_compression_and_proxy_buffering(stream_env) -> None:
    client, _, _ = stream_env
    response = client.post("/api/ai/chat/stream", json=chat_payload(), headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache, no-transform"
    assert response.headers["x-accel-buffering"] == "no"
    assert response.headers.get("content-encoding", "identity") == "identity"


def test_reset_is_forwarded_and_done_carries_grounding(stream_env, provider, clock) -> None:
    client, _, _ = stream_env
    unavailable = {"status": "unavailable", "sources": [], "search_suggestions_html": None}
    provider.events = [Reset(), Progress("retrying_without_search"), Delta("Sem busca."), Generation("Sem busca.", unavailable)]
    _, events = post_stream(client, chat_payload())
    assert events[:4] == [GENERATING, ("reset", {}), ("progress", {"stage": "retrying_without_search"}), VERIFYING]
    assert [name for name, _ in events[4:]] == ["delta", "done"]
    assert events[-1][1]["assistant_message"]["grounding"] == {**unavailable, "searched_at": "2026-12-03T12:00:00Z"}


def test_provider_error_during_stream_ends_with_error_and_saves_nothing(stream_env, provider) -> None:
    client, _, engine = stream_env
    provider.events = [Delta("Parcial"), ApiError(504, "ai_timeout", "A resposta demorou demais. Tente novamente.")]
    payload = chat_payload()
    response, events = post_stream(client, payload)
    assert response.status_code == 200
    assert events == [GENERATING, ("error", {"error": {
        "status": 504, "code": "ai_timeout", "message": "A resposta demorou demais. Tente novamente.",
        "retry_after_seconds": None,
    }})]
    with Session(engine) as session:
        assert session.scalar(select(Message)) is None
        assert session.scalar(select(Conversation)) is None
        assert session.scalar(select(AIRequest)).state == "failed"
    # The failed attempt replays as the same HTTP error, without a stream and without generating.
    replay = client.post("/api/ai/chat/stream", json=payload)
    assert replay.status_code == 504
    assert replay.headers["content-type"] == "application/json"
    assert replay.json()["error"]["code"] == "ai_timeout"
    assert provider.calls == 1


def test_rate_limit_from_provider_keeps_retry_after_in_error_event(stream_env, provider) -> None:
    client, _, _ = stream_env
    provider.events = [ApiError(429, "ai_rate_limited", "A cota gratuita está temporariamente indisponível. Tente depois.", retry_after_seconds=60)]
    _, events = post_stream(client, chat_payload())
    assert events == [GENERATING, ("error", {"error": {
        "status": 429, "code": "ai_rate_limited",
        "message": "A cota gratuita está temporariamente indisponível. Tente depois.", "retry_after_seconds": 60,
    }})]


def test_conversation_deleted_during_generation_ends_with_error(stream_env, provider) -> None:
    from app.research.repository import delete_research

    client, owner_id, engine = stream_env
    _, first = post_stream(client, chat_payload())
    conversation_id = UUID(first[-1][1]["conversation_id"])

    def remove():
        with Session(engine) as session:
            delete_research(session, Conversation, conversation_id, owner_id, datetime(2026, 12, 3, 12, tzinfo=UTC))
            session.commit()

    provider.events = [Delta("Parcial"), remove, Generation("Resposta.", None)]
    _, events = post_stream(client, chat_payload(str(conversation_id)))
    assert events[-1][0] == "error"
    assert events[-1][1]["error"]["code"] == "research_not_found"
    with Session(engine) as session:
        assert session.scalar(select(Message)) is None


def test_database_failure_while_saving_ends_with_research_unavailable(stream_env, provider, monkeypatch) -> None:
    from sqlalchemy.exc import OperationalError

    from app.research import service

    client, _, _ = stream_env

    def broken(*_args, **_kwargs):
        raise OperationalError("private SQL", {}, Exception("private connection details"))

    monkeypatch.setattr(service, "complete_chat", broken)
    response, events = post_stream(client, chat_payload())
    assert events[:-1] == [GENERATING, VERIFYING]
    assert events[-1] == ("error", {"error": {
        "status": 503, "code": "research_unavailable",
        "message": "Não foi possível acessar suas pesquisas. Tente novamente.", "retry_after_seconds": None,
    }})
    assert "private" not in response.text


def test_unexpected_producer_failure_is_logged_without_content_and_ends_with_error(stream_env, provider, caplog) -> None:
    client, _, engine = stream_env
    provider.events = [Delta("Parcial"), RuntimeError("conteúdo privado da resposta")]
    with caplog.at_level("ERROR", logger="app.research.service"):
        _, events = post_stream(client, chat_payload())
    assert events[-1][1]["error"]["code"] == "ai_unavailable"
    assert events[-1][1]["error"]["status"] == 503
    assert caplog.records and all("conteúdo privado" not in record.getMessage() for record in caplog.records)
    with Session(engine) as session:
        assert session.scalar(select(AIRequest)).state == "failed"


def test_errors_before_the_stream_use_current_http_contract(stream_env, provider) -> None:
    client, _, _ = stream_env
    invalid = client.post("/api/ai/chat/stream", json=chat_payload(message="  "))
    assert (invalid.status_code, invalid.json()["error"]["code"]) == (422, "validation_error")
    missing = client.post("/api/ai/chat/stream", json=chat_payload(str(uuid4())))
    assert (missing.status_code, missing.json()["error"]["code"]) == (404, "research_not_found")
    _, first = post_stream(client, chat_payload())
    app.dependency_overrides[research_user] = lambda: User(id=uuid4(), email="other@example.com", password_hash="unused")
    app.dependency_overrides[stream_user] = app.dependency_overrides[research_user]
    other = client.post("/api/ai/chat/stream", json=chat_payload(first[-1][1]["conversation_id"]))
    assert (other.status_code, other.json()["error"]["code"]) == (404, "research_not_found")
    app.dependency_overrides.pop(research_user)
    app.dependency_overrides.pop(stream_user)
    unauthenticated = client.post("/api/ai/chat/stream", json=chat_payload())
    assert unauthenticated.status_code == 401
    for response in (invalid, missing, other, unauthenticated):
        assert response.headers["content-type"] == "application/json"
    assert provider.calls == 1


def test_disabled_assistant_and_quota_respond_before_the_stream(stream_env, provider) -> None:
    client, _, engine = stream_env
    provider.ensure_available = lambda: (_ for _ in ()).throw(ApiError(503, "ai_unavailable", "Assistente indisponível."))
    disabled = client.post("/api/ai/chat/stream", json=chat_payload())
    assert (disabled.status_code, disabled.json()["error"]["code"]) == (503, "ai_unavailable")
    with Session(engine) as session:
        assert session.scalar(select(AIRequest)) is None
    del provider.ensure_available
    for _ in range(3):
        assert post_stream(client, chat_payload())[1][-1][0] == "done"
    limited = client.post("/api/ai/chat/stream", json=chat_payload())
    assert (limited.status_code, limited.json()["error"]["code"]) == (429, "ai_rate_limited")
    assert limited.headers["retry-after"]
    assert limited.headers["content-type"] == "application/json"


def usage(engine) -> list[int]:
    with Session(engine) as session:
        return sorted(row.count for row in session.scalars(select(AIUsage)))


def test_replay_of_completed_attempt_is_a_single_done_without_provider_or_quota(stream_env, provider, clock) -> None:
    client, _, engine = stream_env
    payload = chat_payload()
    _, first = post_stream(client, payload)
    before = usage(engine)
    clock[0] += timedelta(minutes=5)
    response, replay = post_stream(client, payload)
    assert response.status_code == 200
    assert replay == [("done", first[-1][1])]
    assert provider.calls == 1
    assert usage(engine) == before


def test_replay_works_across_json_and_stream_routes(stream_env, provider) -> None:
    client, _, _ = stream_env
    json_first = chat_payload()
    saved = client.post("/api/ai/chat", json=json_first).json()
    assert post_stream(client, json_first)[1] == [("done", saved)]
    stream_first = chat_payload()
    _, events = post_stream(client, stream_first)
    assert client.post("/api/ai/chat", json=stream_first).json() == events[-1][1]
    assert provider.calls == 2


def seed_attempt(engine, owner_id, payload, *, state, created_at, error=None, message=None):
    with Session(engine) as session:
        session.add(AIRequest(
            user_id=owner_id, request_id=UUID(payload["request_id"]), kind="conversation", target_id=None,
            fingerprint=fingerprint("conversation", {"conversation_id": None, "message": message or payload["message"]}),
            state=state, created_at=created_at, error=error,
        ))
        session.commit()


@pytest.mark.parametrize("state,age,error,message,status,code", [
    ("failed", timedelta(seconds=1), {"status": 502, "code": "ai_invalid_response", "message": "Inválida.", "retry_after_seconds": None}, None, 502, "ai_invalid_response"),
    ("processing", timedelta(seconds=89), None, None, 409, "request_in_progress"),
    ("processing", timedelta(seconds=90), None, None, 504, "ai_timeout"),
    ("completed", timedelta(seconds=1), None, "Outro conteúdo", 409, "research_conflict"),
    ("completed", timedelta(hours=24), None, None, 409, "research_conflict"),
])
def test_replay_table_responds_without_stream(stream_env, provider, clock, state, age, error, message, status, code) -> None:
    client, owner_id, engine = stream_env
    payload = chat_payload()
    seed_attempt(engine, owner_id, payload, state=state, created_at=clock[0] - age, error=error, message=message)
    response = client.post("/api/ai/chat/stream", json=payload)
    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    assert response.json()["error"]["code"] == code
    assert provider.calls == 0
    assert usage(engine) == []


# --- B5: disconnection and server resources (real uvicorn server) ----------------------------


@pytest.fixture
def live_server(stream_env):
    config = uvicorn.Config(app, host="127.0.0.1", port=0, lifespan="off", log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "uvicorn did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}", stream_env
    finally:
        server.should_exit = True
        thread.join(10)


def wait_until(condition, seconds=10.0):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "condition not reached"
        time.sleep(0.02)


def attempt_state(engine):
    with Session(engine) as session:
        attempt = session.scalar(select(AIRequest))
        return attempt.state if attempt else None


def test_client_disconnect_does_not_stop_generation_or_saving(live_server, provider, caplog, monkeypatch) -> None:
    monkeypatch.setattr("app.research.routes.PING_SECONDS", 0.05)
    base_url, (_, _, engine) = live_server
    release = threading.Event()
    provider.events = [Delta("Primeiro trecho. "), lambda: release.wait(10), Delta("Resto."), Generation("Primeiro trecho. Resto.", None)]
    with caplog.at_level("ERROR"), httpx.Client(base_url=base_url, timeout=10) as client:
        with client.stream("POST", "/api/ai/chat/stream", json=chat_payload()) as response:
            assert response.status_code == 200
            first = next(response.iter_text())
            assert parse_events(first) == [GENERATING]
        # Connection closed before the final event; now the provider finishes.
        release.set()
        wait_until(lambda: attempt_state(engine) == "completed")
        with Session(engine) as session:
            saved = [row.content for row in session.scalars(select(Message).order_by(Message.position))]
        assert saved == ["Um notebook para estudar", "Primeiro trecho. Resto."]
    assert not [record for record in caplog.records if record.levelname == "ERROR"]


def test_other_requests_are_served_while_a_stream_waits_for_the_provider(live_server, provider, monkeypatch) -> None:
    monkeypatch.setattr("app.research.routes.PING_SECONDS", 0.05)
    base_url, _ = live_server
    release = threading.Event()
    provider.events = [Delta("Início. "), lambda: release.wait(10), Generation("Início. Fim.", None)]
    try:
        with httpx.Client(base_url=base_url, timeout=10) as streaming, httpx.Client(base_url=base_url, timeout=5) as other:
            with streaming.stream("POST", "/api/ai/chat/stream", json=chat_payload()) as response:
                chunks = response.iter_text()
                assert parse_events(next(chunks)) == [GENERATING]
                # Several concurrent requests while the producer is parked on the provider.
                for _ in range(5):
                    assert other.get("/api/ai/capabilities").status_code == 200
                release.set()
                rest = "".join(chunks)
            assert "event: done" in rest
    finally:
        release.set()


def test_ping_comment_keeps_idle_stream_alive(live_server, provider, monkeypatch) -> None:
    from app.research import routes

    base_url, _ = live_server
    monkeypatch.setattr(routes, "PING_SECONDS", 0.05)
    release = threading.Event()
    provider.events = [lambda: release.wait(10), Generation("Fim.", None)]
    try:
        with httpx.Client(base_url=base_url, timeout=10) as client, client.stream("POST", "/api/ai/chat/stream", json=chat_payload()) as response:
            chunks = response.iter_text()
            assert parse_events(next(chunks)) == [GENERATING]
            assert next(chunks).startswith(": ping")
            release.set()
            body = "".join(chunks)
        assert [name for name, _ in parse_events(body)][-1] == "done"
    finally:
        release.set()


# --- Real PostgreSQL ------------------------------------------------------------------------


@pytest.fixture
def postgres_stream(monkeypatch, clock, provider):
    test_url = os.environ.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.skip("TEST_DATABASE_URL é obrigatória para a evidência PostgreSQL da spec 0068")
    from alembic.config import Config

    from alembic import command

    monkeypatch.setenv("DATABASE_URL", test_url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(test_url.replace("postgresql://", "postgresql+psycopg://", 1))
    owner_id = uuid4()
    with Session(engine) as session:
        session.execute(delete(AIUsage))
        session.add(User(id=owner_id, email=f"{owner_id}@example.com", password_hash="unused"))
        session.commit()
    install(engine, owner_id, clock, provider)
    # The producer uses the production session factory (create_database_engine from DATABASE_URL).
    app.dependency_overrides.pop(producer_sessions)
    from app.db import create_database_engine

    create_database_engine.cache_clear()
    try:
        yield TestClient(app), owner_id, engine
    finally:
        app.dependency_overrides.clear()
        with Session(engine) as session:
            ids = list(session.scalars(select(Conversation.id).where(Conversation.user_id == owner_id)))
            session.execute(delete(Message).where(Message.conversation_id.in_(ids)))
            session.execute(delete(Conversation).where(Conversation.user_id == owner_id))
            session.execute(delete(AIRequest).where(AIRequest.user_id == owner_id))
            session.execute(delete(User).where(User.id == owner_id))
            session.execute(delete(AIUsage))
            session.commit()
        create_database_engine().dispose()
        create_database_engine.cache_clear()
        engine.dispose()


def test_real_postgres_stream_persists_in_producer_session_and_replays(postgres_stream, provider) -> None:
    client, owner_id, engine = postgres_stream
    payload = chat_payload()
    _, events = post_stream(client, payload)
    assert events[:2] == [GENERATING, VERIFYING]
    assert [name for name, _ in events[2:]] == ["delta", "done"]
    done = events[-1][1]
    with Session(engine) as session:
        attempt = session.scalar(select(AIRequest).where(AIRequest.user_id == owner_id))
        assert attempt.state == "completed"
        assert attempt.result == done
        rows = list(session.scalars(select(Message).where(Message.conversation_id == UUID(done["conversation_id"]))))
        assert sorted(row.content for row in rows) == ["Olá, mundo.", "Um notebook para estudar"]
    assert post_stream(client, payload)[1] == [("done", done)]
    assert client.post("/api/ai/chat", json=payload).json() == done
    assert provider.calls == 1
    provider.events = [Delta("x"), ApiError(504, "ai_timeout", "A resposta demorou demais. Tente novamente.")]
    failed = chat_payload()
    assert post_stream(client, failed)[1][-1][1]["error"]["code"] == "ai_timeout"
    with Session(engine) as session:
        assert session.scalar(select(AIRequest).where(AIRequest.request_id == UUID(failed["request_id"]))).state == "failed"


# --- Review fixes: stream ceiling, producer robustness and concurrency -----------------------


def test_stream_without_final_event_ends_with_timeout_after_the_ceiling(live_server, provider, monkeypatch) -> None:
    from app.research import routes

    base_url, _ = live_server
    monkeypatch.setattr(routes, "PING_SECONDS", 0.05)
    monkeypatch.setattr(routes, "STREAM_MAX_SECONDS", 0.3)
    release = threading.Event()
    provider.events = [Delta("Início."), lambda: release.wait(10), Generation("Início.", None)]
    try:
        with httpx.Client(base_url=base_url, timeout=10) as client:
            started = time.monotonic()
            body = client.post("/api/ai/chat/stream", json=chat_payload()).text
            elapsed = time.monotonic() - started
        events = parse_events(body)
        assert [name for name, _ in events] == ["progress", "error"]
        assert events[-1][1]["error"]["status"] == 504
        assert events[-1][1]["error"]["code"] == "ai_timeout"
        assert elapsed < 5
    finally:
        release.set()


@pytest.mark.parametrize("failure", [RuntimeError("private"), KeyboardInterrupt()])
def test_producer_always_publishes_a_final_event(failure) -> None:
    from app.research.schemas import ChatInput
    from app.research.service import run_chat_stream

    published = []

    def broken_sessions():
        raise failure

    payload = ChatInput.model_validate(chat_payload())
    if isinstance(failure, KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            run_chat_stream(broken_sessions, uuid4(), payload, [], StreamProvider(), lambda: None, published.append)
    else:
        run_chat_stream(broken_sessions, uuid4(), payload, [], StreamProvider(), lambda: None, published.append)
    [final] = published
    assert isinstance(final, ApiError)
    assert (final.status_code, final.code) == (503, "ai_unavailable")


def test_broken_producer_session_reaches_the_client_as_error(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, engine = stream_env
    monkeypatch.setattr(routes, "STREAM_MAX_SECONDS", 5.0)  # Safety net: a hang would be a 504, not a stuck test.
    opened = []

    def broken_in_producer():
        # The reservation (first session) works; the producer thread cannot open its own.
        opened.append(True)
        if len(opened) == 2:
            raise RuntimeError("private")
        return Session(engine)

    app.dependency_overrides[producer_sessions] = lambda: broken_in_producer
    _, events = post_stream(client, chat_payload())
    assert events == [("error", {"error": {
        "status": 503, "code": "ai_unavailable", "message": "Assistente indisponível no momento.",
        "retry_after_seconds": None,
    }})]


def test_full_stream_capacity_answers_503_before_reserving(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, engine = stream_env
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)
    assert slots.acquire(blocking=False)  # Another stream holds the only slot.
    response = client.post("/api/ai/chat/stream", json=chat_payload())
    assert response.status_code == 503
    assert response.headers["content-type"] == "application/json"
    assert response.json()["error"]["code"] == "ai_unavailable"
    assert provider.calls == 0
    with Session(engine) as session:
        assert session.scalar(select(AIRequest)) is None
    assert usage(engine) == []
    slots.release()
    assert post_stream(client, chat_payload())[1][-1][0] == "done"


def test_stream_slots_are_returned_after_success_errors_and_replays(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, _ = stream_env
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)

    def slot_free():
        if slots.acquire(timeout=5):
            slots.release()
            return True
        return False

    payload = chat_payload()
    assert post_stream(client, payload)[1][-1][0] == "done"
    assert slot_free()
    assert post_stream(client, payload)[1][0][0] == "done"  # Replay.
    assert slot_free()
    assert client.post("/api/ai/chat/stream", json=chat_payload(str(uuid4()))).status_code == 404
    assert slot_free()
    provider.events = [ApiError(504, "ai_timeout", "A resposta demorou demais. Tente novamente.")]
    assert post_stream(client, chat_payload())[1][-1][0] == "error"
    assert slot_free()


# --- Second review: replay with full capacity, cancellation and failure bookkeeping ----------


def test_completed_replay_is_served_even_with_full_capacity(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, owner_id, engine = stream_env
    payload = chat_payload()
    _, first = post_stream(client, payload)
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)
    assert slots.acquire(blocking=False)  # Server full.
    assert post_stream(client, payload)[1] == [("done", first[-1][1])]
    in_progress = chat_payload()
    seed_attempt(engine, owner_id, in_progress, state="processing", created_at=datetime(2026, 12, 3, 12, tzinfo=UTC))
    response = client.post("/api/ai/chat/stream", json=in_progress)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "request_in_progress")
    assert provider.calls == 1
    assert slots.acquire(blocking=False) is False  # The replay never took the busy slot.


def test_failed_thread_start_releases_slot_and_fails_attempt(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, engine = stream_env
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)

    def refuse(_target):
        raise RuntimeError("can't start new thread")

    monkeypatch.setattr(routes, "start_producer", refuse)
    payload = chat_payload()
    response = client.post("/api/ai/chat/stream", json=payload)
    assert (response.status_code, response.json()["error"]["code"]) == (503, "ai_unavailable")
    with Session(engine) as session:
        attempt = session.scalar(select(AIRequest))
        assert (attempt.state, attempt.error["code"]) == ("failed", "ai_unavailable")
    assert slots.acquire(blocking=False)
    slots.release()
    assert client.post("/api/ai/chat/stream", json=payload).json()["error"]["code"] == "ai_unavailable"


def test_cancellation_during_reservation_still_starts_the_producer(stream_env, provider, clock, monkeypatch) -> None:
    import asyncio

    from app.research import routes
    from app.research.schemas import ChatInput

    _, owner_id, engine = stream_env
    reserving, release = threading.Event(), threading.Event()
    original = routes.reserve_stream

    def slow_reserve(*args, **kwargs):
        reserving.set()
        release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(routes, "reserve_stream", slow_reserve)
    payload = ChatInput.model_validate(chat_payload())
    user = User(id=owner_id, email="stream@example.com", password_hash="unused")

    async def scenario():
        task = asyncio.create_task(routes.chat_stream(
            payload=payload, user=user, provider=provider, clock=lambda: clock[0], sessions=lambda: Session(engine),
        ))
        await asyncio.to_thread(reserving.wait, 5)
        task.cancel()  # The client went away while the attempt was being reserved.
        release.set()
        with suppress(asyncio.CancelledError):
            await task
        # The server's loop keeps running after a cancelled request: keep this one alive too.
        await asyncio.to_thread(wait_until, lambda: attempt_state(engine) == "completed")

    asyncio.run(scenario())
    assert provider.calls == 1


class ClosingFails:
    """Session context whose exit fails after the work is done (e.g. connection lost on close)."""

    def __init__(self, engine):
        self.session = Session(engine)

    def __enter__(self):
        return self.session

    def __exit__(self, *_args):
        from sqlalchemy.exc import OperationalError

        self.session.close()
        raise OperationalError("private SQL", {}, Exception("private"))


def processing_attempt(engine, owner_id, clock):
    payload = chat_payload()
    seed_attempt(engine, owner_id, payload, state="processing", created_at=clock[0])
    with Session(engine) as session:
        return session.scalar(select(AIRequest.id).where(AIRequest.request_id == UUID(payload["request_id"]))), payload


def recover(client, payload):
    return client.get(f"/api/ai/chat/requests/{payload['request_id']}")


def test_concurrent_recovery_on_postgres_preserves_messages_and_quota(postgres_stream, provider):
    client, owner_id, engine = postgres_stream
    first = post_stream(client, chat_payload())[1][-1][1]
    payload = chat_payload(first["conversation_id"])
    saved = post_stream(client, payload)[1][-1][1]
    before = usage(engine)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: recover(client, payload), range(4)))
    assert all(response.status_code == 200 and response.json() == saved for response in results)
    assert usage(engine) == before and provider.calls == 2
    with Session(engine) as session:
        assert len(session.scalars(select(AIRequest).where(AIRequest.user_id == owner_id)).all()) == 2
        rows = session.scalars(select(Message).where(Message.conversation_id == UUID(saved["conversation_id"])))
        assert len(rows.all()) == 4


@pytest.mark.parametrize("case", ["other_owner", "comparison", "deleted", "expired", "24h"])
def test_inaccessible_chat_requests_are_indistinguishable(stream_env, clock, case):
    client, _, engine = stream_env
    unknown = recover(client, chat_payload())
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "research_not_found"
    payload = chat_payload()
    saved = post_stream(client, payload)[1][-1][1]
    if case == "other_owner":
        app.dependency_overrides[research_user] = lambda: User(id=uuid4())
    elif case == "comparison":
        with Session(engine) as session:
            session.scalar(select(AIRequest)).kind = "comparison"
            session.commit()
    elif case == "deleted":
        assert client.delete(f"/api/ai/conversations/{saved['conversation_id']}").status_code == 204
    elif case == "expired":
        with Session(engine) as session:
            session.scalar(select(Conversation)).expires_at = clock[0]
            session.commit()
    else:
        clock[0] += timedelta(hours=24)
    response = recover(client, payload)
    assert response.status_code == 404
    assert response.json() == unknown.json()
    assert response.headers["cache-control"] == "private, no-store"


def test_recovery_requires_session_and_valid_request_id(stream_env):
    client, _, _ = stream_env
    invalid = recover(client, {"request_id": "invalid"})
    assert (invalid.status_code, invalid.json()["error"]["code"]) == (422, "validation_error")
    app.dependency_overrides.pop(research_user)
    unauthorized = recover(client, chat_payload())
    assert (unauthorized.status_code, unauthorized.json()["error"]["code"]) == (401, "unauthenticated")
    assert invalid.headers["cache-control"] == unauthorized.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("auth", [False, True])
def test_only_temporary_recovery_failures_are_retryable(stream_env, auth):
    from sqlalchemy.exc import OperationalError

    from app.auth.routes import SESSION_COOKIE

    client, _, _ = stream_env

    class BrokenDatabase:
        def scalar(self, *_args):
            raise OperationalError("private SQL", {}, Exception("private"))

    app.dependency_overrides[get_session] = BrokenDatabase
    if auth:
        app.dependency_overrides.pop(research_user)
        client.cookies.set(SESSION_COOKIE, "private")
    response = recover(client, chat_payload())
    assert (response.status_code, response.json()["error"]["code"]) == (503, "recovery_unavailable")
    assert response.headers["retry-after"] == "2"
    assert response.json()["error"]["retry_after_seconds"] == 2
    assert "private" not in response.text


@pytest.mark.parametrize("status,code,wait", [(503, "research_unavailable", None), (429, "ai_rate_limited", 60)])
def test_recovery_replays_terminal_errors_without_retry(stream_env, provider, status, code, wait):
    client, _, _ = stream_env
    provider.events = [ApiError(status, code, "Falha registrada.", retry_after_seconds=wait)]
    payload = chat_payload()
    post_stream(client, payload)
    response = recover(client, payload)
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert response.json()["error"]["message"] == "Falha registrada."
    assert response.headers.get("retry-after") == (str(wait) if wait else None)
    assert provider.calls == 1


def test_recovery_records_only_safe_outcomes(stream_env, provider, clock, caplog, monkeypatch):
    monkeypatch.setattr(chat_logger, "handlers", [caplog.handler])
    monkeypatch.setattr(chat_logger, "propagate", False)
    client, owner_id, engine = stream_env
    payload = chat_payload(message="Um notebook para pesquisa confidencial")
    provider.events = [Generation("resposta confidencial", SEARCHED)]
    _, pending = processing_attempt(engine, owner_id, clock)
    missing = chat_payload()
    with caplog.at_level("INFO", logger=chat_logger.name):
        _, events = post_stream(client, payload)
        before = usage(engine)
        saved = recover(client, payload)
        assert saved.status_code == 200
        assert saved.json() == events[-1][1]
        assert saved.headers["cache-control"] == "private, no-store"
        assert recover(client, pending).status_code == 202
        assert recover(client, missing).status_code == 404
    assert usage(engine) == before and provider.calls == 1
    records = [record for record in caplog.records if record.name == chat_logger.name]
    assert [(record.operation, record.outcome, record.request_id) for record in records] == [
        ("stream", "accepted", payload["request_id"]),
        ("recovery", "recovered", payload["request_id"]),
        ("recovery", "pending", pending["request_id"]),
        ("recovery", "failed", missing["request_id"]),
    ]
    assert records[-1].code == "research_not_found"
    for marker in ("confidencial", "loja.example", "stream@example.com", "Loja X", "private"):
        assert marker not in str([vars(record) for record in records])


def test_recovery_is_read_only_and_keeps_initial_attempt_deadlines(stream_env, provider, clock):
    client, owner_id, engine = stream_env
    attempt_id, payload = processing_attempt(engine, owner_id, clock)
    clock[0] += timedelta(seconds=89)
    waiting = recover(client, payload)
    assert waiting.status_code == 202
    assert waiting.json() == {"request_id": payload["request_id"], "state": "processing", "retry_after_seconds": 2}
    assert waiting.headers["retry-after"] == "2"
    assert waiting.headers["cache-control"] == "private, no-store"
    clock[0] += timedelta(seconds=1)
    timeout = recover(client, payload)
    assert (timeout.status_code, timeout.json()["error"]["code"]) == (504, "ai_timeout")
    assert timeout.headers["cache-control"] == "private, no-store"
    with Session(engine) as session:
        assert session.get(AIRequest, attempt_id).state == "processing"
    assert provider.calls == 0 and usage(engine) == []


def test_storage_error_on_close_does_not_replace_the_recorded_error(stream_env, provider, clock) -> None:
    from app.research.schemas import ChatInput
    from app.research.service import run_chat_stream

    _, owner_id, engine = stream_env
    attempt_id, payload = processing_attempt(engine, owner_id, clock)
    provider.events = [ApiError(504, "ai_timeout", "A resposta demorou demais. Tente novamente.")]
    published = []
    run_chat_stream(lambda: ClosingFails(engine), attempt_id, ChatInput.model_validate(payload), [], provider, lambda: clock[0], published.append)
    assert published[:-1] == [Progress("generating")]
    final = published[-1]
    assert final.code == "ai_timeout"
    with Session(engine) as session:
        assert session.get(AIRequest, attempt_id).error["code"] == "ai_timeout"


@pytest.mark.parametrize("failure", ["session", "interrupt"])
def test_producer_failure_outside_generation_marks_attempt_failed(stream_env, provider, clock, failure) -> None:
    from app.research.schemas import ChatInput
    from app.research.service import run_chat_stream

    _, owner_id, engine = stream_env
    attempt_id, payload = processing_attempt(engine, owner_id, clock)
    calls = []

    def sessions():
        calls.append(True)
        if failure == "session" and len(calls) == 1:
            raise RuntimeError("private")
        return Session(engine)

    provider.events = [KeyboardInterrupt()]
    published = []
    run = lambda: run_chat_stream(sessions, attempt_id, ChatInput.model_validate(payload), [], provider, lambda: clock[0], published.append)
    if failure == "interrupt":
        with pytest.raises(KeyboardInterrupt):
            run()
    else:
        run()
    assert published[:-1] == ([Progress("generating")] if failure == "interrupt" else [])
    final = published[-1]
    assert (final.status_code, final.code) == (503, "ai_unavailable")
    with Session(engine) as session:
        attempt = session.get(AIRequest, attempt_id)
        assert (attempt.state, attempt.error["code"]) == ("failed", "ai_unavailable")


# --- Third review: own reservation session and single slot ownership -------------------------


class ForbiddenSession:
    """The request's session: torn down by FastAPI on cancellation, so the reservation must not use it."""

    def __getattr__(self, name):
        raise AssertionError(f"request session used by the stream route: {name}")


def test_reservation_never_uses_the_request_session(stream_env, provider) -> None:
    client, _, _ = stream_env

    def forbidden():
        yield ForbiddenSession()

    app.dependency_overrides[get_session] = forbidden
    payload = chat_payload()
    assert post_stream(client, payload)[1][-1][0] == "done"
    assert post_stream(client, payload)[1][0][0] == "done"  # Replay path too.
    assert client.post("/api/ai/chat/stream", json=chat_payload(str(uuid4()))).status_code == 404


def precheck_misses_once(monkeypatch):
    """The 24 h cleanup removes the attempt between the route's pre-check and the reservation."""
    from app.research import repository

    original = repository.request_by_id
    calls = []

    def lookup(*args, **kwargs):
        calls.append(True)
        return object() if len(calls) == 1 else original(*args, **kwargs)

    monkeypatch.setattr(repository, "request_by_id", lookup)


def test_new_attempt_after_precheck_takes_its_own_slot_once(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, _ = stream_env
    slots = threading.BoundedSemaphore(2)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)
    assert slots.acquire(blocking=False)  # Another stream holds one slot for the whole test.
    precheck_misses_once(monkeypatch)
    assert post_stream(client, chat_payload())[1][-1][0] == "done"
    assert slots.acquire(timeout=5)  # The producer gave back the slot it took...
    assert slots.acquire(blocking=False) is False  # ...and only that one: capacity is still 2.


def test_new_attempt_after_precheck_without_free_slot_fails_before_streaming(stream_env, provider, monkeypatch) -> None:
    from app.research import routes

    client, _, engine = stream_env
    slots = threading.BoundedSemaphore(1)
    monkeypatch.setattr(routes, "STREAM_SLOTS", slots)
    assert slots.acquire(blocking=False)
    precheck_misses_once(monkeypatch)
    response = client.post("/api/ai/chat/stream", json=chat_payload())
    assert (response.status_code, response.json()["error"]["code"]) == (503, "ai_unavailable")
    assert provider.calls == 0
    with Session(engine) as session:
        attempt = session.scalar(select(AIRequest))
        assert (attempt.state, attempt.error["code"]) == ("failed", "ai_unavailable")


def test_unexpected_opening_failure_is_logged_by_class_only(stream_env, provider, monkeypatch, caplog) -> None:
    from app.research import routes

    client, _, _ = stream_env

    def broken(*_args, **_kwargs):
        raise RuntimeError("conteúdo privado")

    monkeypatch.setattr(routes, "reserve_stream", broken)
    with caplog.at_level("ERROR", logger="app.research.routes"), pytest.raises(RuntimeError):
        client.post("/api/ai/chat/stream", json=chat_payload())
    messages = [record.getMessage() for record in caplog.records if record.name == "app.research.routes"]
    assert any("RuntimeError" in message for message in messages)
    assert all("conteúdo privado" not in message for message in messages)


# --- Fourth review: no pooled connection held while the stream waits for the model -----------


def test_open_stream_holds_no_database_connection_and_still_renews_the_cookie(live_server, provider, monkeypatch) -> None:
    import hashlib

    from app.auth.sessions import SESSION_COOKIE
    from app.products.models import UserSession

    monkeypatch.setattr("app.research.routes.PING_SECONDS", 0.05)
    base_url, (_, owner_id, engine) = live_server
    # Real cookie authentication (no user override), with a session due for renewal.
    app.dependency_overrides.pop(research_user, None)
    app.dependency_overrides.pop(stream_user, None)
    token = "token-de-teste-0068"
    now = datetime.now(UTC)
    with Session(engine) as session:
        session.add(UserSession(
            user_id=owner_id, token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=now + timedelta(hours=2), absolute_expires_at=now + timedelta(days=7),
        ))
        session.commit()
    release = threading.Event()
    provider.events = [Delta("Início. "), lambda: release.wait(10), Generation("Início. Fim.", None)]
    try:
        with (
            httpx.Client(base_url=base_url, timeout=10, cookies={SESSION_COOKIE: token}) as client,
            client.stream("POST", "/api/ai/chat/stream", json=chat_payload()) as response,
        ):
            assert response.status_code == 200
            chunks = response.iter_text()
            assert parse_events(next(chunks)) == [GENERATING]
            # Waiting for the model: neither the auth session nor the reservation keeps a connection.
            assert engine.pool.checkedout() == 0
            release.set()
            assert "event: done" in "".join(chunks)
            assert SESSION_COOKIE in response.headers.get("set-cookie", "")
        with Session(engine) as session:
            renewed = session.scalar(select(UserSession).where(UserSession.user_id == owner_id))
            assert renewed.expires_at.replace(tzinfo=UTC) > now + timedelta(hours=20)
    finally:
        release.set()


def test_stream_security_refusal_discards_all_chunks_and_is_replayed(stream_env, provider, caplog):
    client, _, engine = stream_env
    provider.events = [
        Delta("texto parcial privado"), ApiError(422, "ai_guardrail_blocked", "Resposta bloqueada por segurança."),
    ]
    payload = chat_payload()
    _, events = post_stream(client, payload)
    assert events[:-1] == [GENERATING]
    assert "texto parcial privado" not in str(events)
    assert events[-1][1]["error"]["code"] == "ai_guardrail_blocked"
    assert any(getattr(record, "request_id", None) == payload["request_id"] for record in caplog.records)
    assert client.post("/api/ai/chat", json=payload).status_code == 422
    assert provider.calls == 1
    with Session(engine) as session:
        assert session.scalar(select(Message)) is None
        assert session.scalar(select(AIRequest)).result is None


def test_input_credential_prevents_stream_opening(stream_env, provider):
    client, _, engine = stream_env
    payload = chat_payload(message="Compare esta TV. token=FICTICIOSEMVALOR")
    response = client.post("/api/ai/chat/stream", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "ai_guardrail_blocked"
    assert "FICTICIOSEMVALOR" not in response.text
    assert provider.calls == 0
    with Session(engine) as session:
        for model in (AIRequest, AIUsage, Conversation, Message):
            assert session.scalar(select(model)) is None


def test_stream_price_response(stream_env, provider, price_response):
    client, _, engine = stream_env
    text, expected = price_response
    provider.events = [Delta(text[:12]), Delta(text[12:]), Generation(text, None)]
    response, events = post_stream(client, chat_payload())
    if expected is None:
        assert [name for name, _ in events] == ["progress", "progress", "error"]
        assert events[-1][1]["error"]["code"] == "ai_guardrail_blocked"
        assert text[:12] not in response.text and "R$" not in response.text
        with Session(engine) as session:
            assert session.scalar(select(Message)) is None
    else:
        assert [data["text"] for name, data in events if name == "delta"] == [expected]
        assert events[-1][1]["assistant_message"]["content"] == expected
