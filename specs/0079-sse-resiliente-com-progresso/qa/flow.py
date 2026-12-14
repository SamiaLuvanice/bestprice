"""Teste local da 0079. Usa schema descartável em PostgreSQL local e Chromium do frontend."""

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from http.cookies import SimpleCookie
from pathlib import Path
from threading import Thread
from uuid import uuid4

import uvicorn
from fastapi import Response
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))

from app.auth.routes import issue_session
from app.db import Base, create_database_engine
from app.main import app
from app.products.models import User
from app.research import service
from app.research.models import AIRequest, AIUsage, Conversation, Message
from app.research.provider import get_provider
from app.research.streaming import Delta, Generation


class Provider:
    calls = 0

    def ensure_available(self):
        pass

    def stream_chat(self, history):
        self.calls += 1
        mode = history[-1]["content"].split()[-1]
        yield Delta("Parcial")
        time.sleep(2 if mode == "during" else 0.6)
        grounding = None
        if mode in {"during", "saved"}:
            grounding = {
                "status": "searched",
                "sources": [{"title": "Loja X", "url": "https://loja.example/notebook"}],
                "search_suggestions_html": "<div>Sugestão notebook</div>",
            }
        yield Generation(f"Recomendo um notebook com SSD. Teste {mode}", grounding)


def session_cookie(session):
    user = User(email=f"{uuid4()}@example.com", password_hash="unused")
    session.add(user)
    session.flush()
    response = Response()
    issue_session(session, response, user, datetime.now(UTC))
    return SimpleCookie(response.headers["set-cookie"])["bestprice_session"].value


class Interrupt:
    """Encerra o corpo sem done durante a segunda e a terceira transmissão."""

    count = 0

    async def __call__(self, scope, receive, send):
        if scope.get("path") != "/api/ai/chat/stream":
            return await app(scope, receive, send)
        self.count += 1
        marker = {2: b"event: delta", 3: b"generating"}.get(self.count)
        closed = False

        async def relay(message):
            nonlocal closed
            if closed:
                return
            if marker and marker in message.get("body", b""):
                closed = True
                message = {**message, "more_body": False}
            await send(message)

        await app(scope, receive, relay)


def run(engine):
    provider = Provider()
    app.dependency_overrides[get_provider] = lambda: provider
    original = service.checked_answer

    def pause_verification(*args, **kwargs):
        time.sleep(0.5)
        return original(*args, **kwargs)

    service.checked_answer = pause_verification
    with Session(engine) as session:
        cookies = [session_cookie(session), session_cookie(session)]
    server = uvicorn.Server(uvicorn.Config(Interrupt(), host="127.0.0.1", port=8079, access_log=False))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        assert server.started
        env = {k: v for k, v in os.environ.items() if k not in {"DATABASE_URL", "TEST_DATABASE_URL", "PGPASSWORD"}}
        env.update(QA_COOKIES=json.dumps(cookies), API_PROXY_TARGET="http://127.0.0.1:8079")
        subprocess.run(["node", str(Path(__file__).with_name("browser.cjs").resolve())],
                       cwd=ROOT / "frontend", env=env, timeout=100, check=True)
        with Session(engine) as session:
            counts = [session.scalar(select(func.count()).select_from(model))
                      for model in (AIRequest, Conversation, Message)]
            quota = session.scalar(select(func.sum(AIUsage.count)).where(AIUsage.key.like("global:day:%")))
            print("Gerações, tentativas, conversas, mensagens, cota diária:", provider.calls, *counts, quota)
            assert [provider.calls, *counts, quota] == [4, 4, 2, 8, 4]
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    url = make_url(os.environ["TEST_DATABASE_URL"]).set(drivername="postgresql+psycopg")
    if url.host not in {"127.0.0.1", "localhost"} or url.query:
        raise SystemExit("Use um PostgreSQL local de teste, sem parâmetros adicionais.")
    schema = "qa79_" + uuid4().hex
    db = create_engine(url)
    with db.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        isolated = url.update_query_dict({"options": f"-csearch_path={schema}"})
        os.environ.update(DATABASE_URL=isolated.render_as_string(hide_password=False),
                          AI_ENABLED="true", GEMINI_API_KEY="simulated", AI_WEB_SEARCH_ENABLED="true")
        engine = create_database_engine()
        Base.metadata.create_all(engine)
        run(engine)
    finally:
        create_database_engine().dispose()
        with db.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        db.dispose()
