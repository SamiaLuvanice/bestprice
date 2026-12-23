"""Regras puras de um lote: motivo de cada entrada e o que gravar (spec 0086, contrato da 0084).

Sem banco e sem relógio global: o estado atual e o instante de recebimento entram por parâmetro.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.discovery.schemas import DESTINATION_PATTERN, Entry

# Motivos de `rejection`: a entrada não foi aceita. `duplicate` e `stale` são só redundância.
REFUSALS = frozenset({
    "invalid_destination", "ambiguous_listing", "unknown_validity", "expired",
    "unavailable", "missing_price", "unknown_shipping", "future",
})
Key = tuple[str, str, str]  # publicação, vendedor e variante


@dataclass(frozen=True)
class Current:
    """O que o banco já guarda de uma oferta: a última observação aceita e o último preço da série."""

    observed_at: datetime
    series_price: Decimal | None


@dataclass(frozen=True)
class Outcome:
    index: int
    external_id: str
    reason: str


@dataclass(frozen=True)
class Point:
    """Um registro da série comparável. Só `first` e `changed` chegam aqui."""

    key: Key
    price: Decimal
    observed_at: datetime
    reason: str
    entry_external_id: str


@dataclass
class OfferUpdate:
    entry: Entry  # a observação aceita mais recente da identidade neste lote
    first_observed_at: datetime  # a mais antiga aceita da identidade neste lote
    series_price: Decimal | None  # último preço da série após o lote
    changed: bool = False  # o lote acrescentou um registro à série
    last_change_at: datetime | None = None


@dataclass
class Evaluation:
    outcomes: list[Outcome]
    offers: dict[Key, OfferUpdate] = field(default_factory=dict)
    points: list[Point] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(outcome.reason for outcome in self.outcomes))


def identity(entry: Entry) -> Key:
    return (entry.listing_id or "", entry.seller_id, entry.variant)


def rejection(entry: Entry, now: datetime) -> str | None:
    """Primeiro motivo aplicável, na ordem fixada pelo contrato."""
    if not re.fullmatch(DESTINATION_PATTERN, entry.destination):
        return "invalid_destination"
    if not entry.listing_id or entry.listing_id == entry.catalog_id:
        return "ambiguous_listing"
    expires = entry.expires_instant
    if expires is None:
        return "unknown_validity"
    if expires <= now:
        return "expired"
    if not entry.available:
        return "unavailable"
    if entry.price is None:
        return "missing_price"
    if entry.shipping == "unknown":
        return "unknown_shipping"
    if entry.observed_instant > now:
        return "future"
    return None


def _priority(entries: list[Entry], index: int) -> tuple[datetime, bool, str]:
    entry = entries[index]
    # Mesmo instante: valor incondicional primeiro, depois o menor ID externo. A ordenação é
    # estável, então a primeira posição desempata o restante.
    return entry.observed_instant, entry.condition != "none", entry.external_id


@dataclass
class _State:
    """O que já se sabe de cada identidade, do banco e das entradas aceitas até aqui no lote."""

    latest: dict[Key, datetime]
    series: dict[Key, Decimal | None]


def _update_for(evaluation: Evaluation, state: _State, key: Key, entry: Entry) -> OfferUpdate:
    update = evaluation.offers.get(key)
    if update is None:
        update = OfferUpdate(entry=entry, first_observed_at=entry.observed_instant, series_price=state.series.get(key))
        evaluation.offers[key] = update
    update.entry = entry
    return update


def _record_price(entry: Entry, key: Key, update: OfferUpdate, state: _State, evaluation: Evaluation) -> str:
    price = entry.price_amount
    last = state.series.get(key)
    if last == price:
        return "unchanged"
    reason = "first" if last is None else "changed"
    observed = entry.observed_instant
    state.series[key] = price
    update.series_price, update.changed, update.last_change_at = price, True, observed
    evaluation.points.append(Point(key, price, observed, reason, entry.external_id))
    return reason


def _decide(entry: Entry, now: datetime, state: _State, evaluation: Evaluation) -> str:
    if reason := rejection(entry, now):
        return reason
    key, observed = identity(entry), entry.observed_instant
    previous = state.latest.get(key)
    if previous is not None and previous >= observed:
        return "duplicate" if previous == observed else "stale"
    state.latest[key] = observed
    update = _update_for(evaluation, state, key, entry)
    if entry.condition != "none":
        return "conditional"
    return _record_price(entry, key, update, state, evaluation)


def evaluate(entries: list[Entry], now: datetime, current: dict[Key, Current]) -> Evaluation:
    """Aplica as regras do contrato. A resposta mantém a ordem de envio; só a análise é reordenada."""
    state = _State(
        latest={key: value.observed_at for key, value in current.items()},
        series={key: value.series_price for key, value in current.items()},
    )
    evaluation = Evaluation(outcomes=[])
    reasons = [""] * len(entries)
    for index in sorted(range(len(entries)), key=lambda i: _priority(entries, i)):
        reasons[index] = _decide(entries[index], now, state, evaluation)
    evaluation.outcomes = [
        Outcome(index, entry.external_id, reasons[index]) for index, entry in enumerate(entries)
    ]
    return evaluation
