"""Execução de uma janela de coleta: iniciar, processar, consultar e retomar (spec 0087).

A chave é origem e janela. O processamento roda fora da requisição e renova um prazo a cada lote; se
o processo cai, o prazo vence e o próximo pedido retoma. Cada tentativa reenvia todos os lotes, e a
ingestão da 0086 devolve o resultado original dos que já estavam gravados.
"""

import logging
import re
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.discovery import repository
from app.discovery.errors import DiscoveryError, execution_not_found, run_conflict
from app.discovery.models import DiscoveryExecution
from app.discovery.rules import REFUSALS
from app.discovery.service import content_hash, receive_batch
from app.discovery.synthetic import INSTANT_FORMAT, SourceUnavailable, load_batches

# Descendente de `uvicorn.error`, como o log do chat: o Uvicorn não emite INFO de outros loggers.
logger = logging.getLogger("uvicorn.error.discovery")
LEASE = timedelta(seconds=60)
EXECUTION_ID_PATTERN = r"[a-z]{1,16}-[0-9]{8}T[0-9]{6}Z"
FINISHED = {"succeeded", "partial"}


def execution_key(source: str, window: datetime) -> str:
    return f"{source}-{window:%Y%m%dT%H%M%SZ}"


def _interrupted(execution: DiscoveryExecution, now: datetime) -> bool:
    return execution.status == "running" and execution.lease_expires_at <= now


def view(execution: DiscoveryExecution, now: datetime) -> dict:
    lost = _interrupted(execution, now)
    counts: Counter[str] = Counter()
    for batch in execution.batches:
        counts.update(batch["counts"])
    finished = execution.finished_at
    return {
        "version": 1, "source": execution.source, "execution_id": execution.execution_id,
        "window": execution.window_start.strftime(INSTANT_FORMAT),
        "status": "failed" if lost else execution.status, "attempt": execution.attempt,
        "started_at": execution.started_at.strftime(INSTANT_FORMAT),
        "finished_at": finished.strftime(INSTANT_FORMAT) if finished else None,
        "batches_total": execution.batches_total, "batches": execution.batches, "counts": dict(counts),
        "error": "interrupted" if lost else execution.error,
    }


def begin(session: Session, source: str, window: datetime, now: datetime) -> tuple[dict, bool]:
    """Cria, retoma ou só devolve a execução da janela. O segundo valor diz se é preciso processar."""
    session.execute(select(func.pg_advisory_xact_lock(repository.WRITE_LOCK_KEY)))
    key = execution_key(source, window)
    execution = repository.find_execution(session, key)
    if execution is None:
        # O início ancora os horários da fonte fictícia e vale para todas as tentativas.
        execution = DiscoveryExecution(
            source=source, window_start=window, execution_id=key, attempt=0, started_at=now.replace(microsecond=0),
        )
        session.add(execution)
    elif execution.error == "run_conflict":
        raise run_conflict()
    elif execution.status in FINISHED or (execution.status == "running" and not _interrupted(execution, now)):
        return view(execution, now), False
    execution.status, execution.error, execution.finished_at = "running", None, None
    execution.attempt += 1
    execution.batches_total, execution.batches = 0, []
    execution.lease_expires_at = now + LEASE
    response = view(execution, now)
    session.commit()
    logger.info("discovery execution started id=%s attempt=%s", key, response["attempt"])
    return response, True


def find(session: Session, execution_id: str, now: datetime) -> dict:
    known = re.fullmatch(EXECUTION_ID_PATTERN, execution_id)
    execution = repository.find_execution(session, execution_id) if known else None
    if execution is None:
        raise execution_not_found()
    return view(execution, now)


class Runner:
    """Processa uma tentativa. Tem sessão e relógio próprios porque roda depois da resposta HTTP."""

    def __init__(self, open_session: Callable[[], Session], clock: Callable[[], datetime]) -> None:
        self._open_session = open_session
        self._clock = clock

    def __call__(self, execution_id: str, attempt: int, directory: Path | None) -> None:
        try:
            status, error = self._process(execution_id, attempt, directory), None
        except (SourceUnavailable, SQLAlchemyError):
            status, error = "failed", "source_unavailable"
        except DiscoveryError as refusal:
            status, error = "failed", refusal.code
        except Exception as unexpected:  # noqa: BLE001 - fronteira da tarefa de fundo; o tipo é registrado
            # Sem isto a execução pareceria em andamento até o prazo vencer.
            # Só o tipo vai ao log: a mensagem pode ecoar a carga.
            logger.error("discovery execution error id=%s type=%s", execution_id, type(unexpected).__name__)
            status, error = "failed", "internal_error"
        try:
            current = self._update(execution_id, attempt, status=status, error=error, finished_at=self._clock())
        except SQLAlchemyError:
            # Sem banco não há como registrar o fim: o prazo vence e a execução aparece como interrompida.
            logger.warning("discovery execution result not stored id=%s", execution_id)
            return
        if not current:
            logger.info("discovery execution superseded id=%s attempt=%s", execution_id, attempt)
            return
        logger.info("discovery execution finished id=%s attempt=%s status=%s error=%s", execution_id, attempt, status, error)

    def _process(self, execution_id: str, attempt: int, directory: Path | None) -> str:
        with self._open_session() as session:
            execution = repository.find_execution(session, execution_id)
            anchor = execution.started_at if execution else None
        if anchor is None:
            raise SourceUnavailable
        batches = load_batches(directory, execution_id, anchor)
        done: list[dict] = []
        for batch in batches:
            with self._open_session() as session:
                result = receive_batch(session, batch, content_hash(batch.model_dump()), self._clock())
            done.append({"run_id": batch.run_id, "counts": result["counts"]})
            self._update(
                execution_id, attempt, batches_total=len(batches), batches=list(done),
                lease_expires_at=self._clock() + LEASE,
            )
        refused = any(reason in REFUSALS for batch in done for reason in batch["counts"])
        return "partial" if refused else "succeeded"

    def _update(self, execution_id: str, attempt: int, **values: object) -> bool:
        """Só a tentativa atual escreve: uma tentativa antiga que ainda esteja viva é ignorada."""
        with self._open_session() as session:
            current = repository.update_execution(session, execution_id, attempt, values)
            session.commit()
            return current
