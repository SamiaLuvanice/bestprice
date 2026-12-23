import asyncio
import logging
from typing import NamedTuple

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth.limiter import purge_signup_attempts
from app.auth.login_limiter import purge_login_failures
from app.auth.sessions import purge_expired_sessions
from app.auth.settings import login_settings, signup_settings
from app.db import create_database_engine
from app.discovery.repository import purge_expired_discovery
from app.discovery.settings import discovery_retention
from app.research.repository import purge_expired
from app.research.service import now_utc

logger = logging.getLogger(__name__)
CLEANUP_INTERVAL_SECONDS = 3600


class PurgeCounts(NamedTuple):
    research: int
    sessions: int


def purge_database() -> PurgeCounts:
    # Uma transação para todos os purges, de propósito: se um falha, nenhum é confirmado e o
    # ciclo seguinte refaz tudo. Nada vencido fica acessível nesse intervalo, porque cada
    # leitura (pesquisas, limites, sessões) já recusa o que venceu, com ou sem limpeza.
    with Session(create_database_engine()) as session:
        now = now_utc()
        count = purge_expired(session, now)
        # Não retém o HMAC da origem de quem não volta: com o purge na partida e a cada hora
        # enquanto a API está acordada, a retenção fica em ≈ janela + 1 h. Se a instância
        # hiberna (Render Free), a próxima partida apaga o que venceu durante o sono.
        purge_signup_attempts(session, now, signup_settings().rate_limit_window)
        # Mesma cadência para as falhas de login: os HMACs de origem e e-mail saem com a janela.
        purge_login_failures(session, now, login_settings().window)
        # Sessões terminadas não guardam o vínculo conta–acesso; a validade nunca depende disto.
        sessions = purge_expired_sessions(session, now)
        # Ofertas de terceiros vencidas além da retenção; nada do acompanhamento pessoal é tocado.
        purge_expired_discovery(session, now, discovery_retention())
        session.commit()
        return PurgeCounts(research=count, sessions=sessions)


async def _run_cleaner(cleaner) -> None:
    try:
        await run_in_threadpool(cleaner)
    except (SQLAlchemyError, RuntimeError, OSError):
        logger.warning("Research expiration cleanup unavailable; expired records remain inaccessible.")


async def cleanup_loop(interval: float = CLEANUP_INTERVAL_SECONDS, cleaner=purge_database) -> None:
    # A primeira limpeza roda em tarefa de fundo e em threadpool: a partida e o health
    # não esperam pelo banco, e uma falha só gera aviso.
    await _run_cleaner(cleaner)
    while True:
        await asyncio.sleep(interval)
        await _run_cleaner(cleaner)


if __name__ == "__main__":
    counts = purge_database()
    print(f"Pesquisas expiradas removidas: {counts.research}")
    print(f"Sessões terminadas removidas: {counts.sessions}")
