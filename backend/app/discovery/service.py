"""Recebe um lote numa única transação: chave de repetição, regras e gravação (spec 0086).

Todo lote começa com um lock consultivo de escrita da descoberta, que serializa os lotes. Assim a
verificação da chave, a leitura do estado atual e as gravações não competem entre si, sem ordenar
locks por identidade. Se a transação falha, nada é registrado e o mesmo lote pode ser reenviado.
"""

import hashlib
import json
import logging
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.discovery import repository
from app.discovery.assessment import Assessment, assess, history_allowed
from app.discovery.errors import run_conflict
from app.discovery.models import DiscoveryOffer, DiscoveryRun
from app.discovery.rules import evaluate, identity
from app.discovery.schemas import Batch

# Descendente de `uvicorn.error`, como o log do chat: o Uvicorn não emite INFO de outros loggers.
logger = logging.getLogger("uvicorn.error.discovery")
ACCEPTED = {"first", "changed", "unchanged", "conditional"}


def content_hash(document: dict) -> str:
    """Hash do conteúdo canônico: ordem das propriedades não importa, a ordem dos itens sim."""
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _response(source: str, run: DiscoveryRun, items: list) -> dict:
    return {
        "version": 1, "source": source, "run_id": run.run_id, "counts": run.counts,
        "results": [{"index": i.position, "external_id": i.external_id, "reason": i.reason} for i in items],
    }


def receive_batch(session: Session, batch: Batch, digest: str, now: datetime) -> dict:
    session.execute(select(func.pg_advisory_xact_lock(repository.WRITE_LOCK_KEY)))
    existing_run = repository.find_run(session, batch.source, batch.run_id)
    if existing_run is not None:
        items = repository.run_items(session, existing_run)
        response = _response(batch.source, existing_run, items)
        stored_hash = existing_run.content_hash
        session.rollback()
        if stored_hash != digest:
            raise run_conflict()
        return response

    keys = sorted({identity(entry) for entry in batch.items if entry.listing_id})
    offers = repository.load_offers(session, batch.source, keys)
    evaluation = evaluate(batch.items, now, repository.current_state(session, offers))
    run = DiscoveryRun(
        source=batch.source, run_id=batch.run_id, content_hash=digest, received_at=now,
        counts=evaluation.counts,
    )
    session.add(run)
    session.flush()
    saved = repository.save_offers(session, batch.source, run, evaluation.offers, offers)
    repository.save_points(session, run, saved, evaluation.points)
    offer_ids = {
        outcome.index: saved[identity(batch.items[outcome.index])].id
        for outcome in evaluation.outcomes if outcome.reason in ACCEPTED
    }
    repository.save_items(session, run, evaluation.outcomes, offer_ids)
    response = {
        "version": 1, "source": batch.source, "run_id": batch.run_id, "counts": evaluation.counts,
        "results": [
            {"index": o.index, "external_id": o.external_id, "reason": o.reason} for o in evaluation.outcomes
        ],
    }
    session.commit()
    # Só identificador, origem e contagens: nunca a carga, os destinos nem a credencial.
    logger.info("discovery batch run_id=%r source=%s counts=%s", batch.run_id, batch.source, evaluation.counts)
    return response


def assess_offers(session: Session, offers: Sequence[DiscoveryOffer], now: datetime) -> list[Assessment]:
    """Avalia ofertas já lidas, na mesma ordem (spec 0088). Só lê, e só das fontes que permitem histórico."""
    series = repository.load_series(session, [offer.id for offer in offers if history_allowed(offer.source)])
    return [assess(offer, series.get(offer.id, []), now) for offer in offers]
