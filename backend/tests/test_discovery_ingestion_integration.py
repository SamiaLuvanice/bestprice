"""Ingestão de lotes em PostgreSQL real (spec 0086): cenário da 0084, repetição, isolamento e retenção."""

import json
import threading
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.discovery import repository
from app.discovery.errors import DiscoveryError
from app.discovery.routes import parse_batch
from tests.discovery_support import (
    DISCOVERY_TABLES,
    PERSONAL_TABLES,
    at,
    example,
    ingest,
    migrated_engine,
    rows,
    seed_personal_data,
    snapshot,
)

OFFERS = (
    "SELECT external_id, price, condition, last_observed_at, last_changed_at, first_observed_at "
    "FROM discovery_offers"
)
STORED = DISCOVERY_TABLES[:4]
SERIES = ("discovery_offers", "discovery_price_observations")
RETENTION = timedelta(days=7)


@pytest.fixture
def engine(monkeypatch):
    engine = migrated_engine(monkeypatch)
    seed_personal_data(engine)
    yield engine
    engine.dispose()


def offers(engine) -> dict[str, tuple]:
    return {row[0]: row for row in rows(engine, OFFERS)}


def purge(engine, now):
    with Session(engine) as session:
        result = repository.purge_expired_discovery(session, now, RETENTION)
        session.commit()
        return result


def test_scenario_two_batches_and_resend_match_reference_results(engine):
    assert ingest(engine, example("batch-1"), at(10)) == example("result-1")
    first_state = snapshot(engine, STORED)
    assert len(rows(engine, "SELECT 1 FROM discovery_offers")) == 4
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 3

    # 10h05: o reenvio devolve o resultado original e não renova nem cria nada.
    assert ingest(engine, example("batch-1"), at(10, 5)) == example("result-1")
    assert snapshot(engine, STORED) == first_state

    assert ingest(engine, example("batch-2"), at(10, 30)) == example("result-2")
    state = offers(engine)
    assert set(state) == {"A", "B", "C", "D"}
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 4
    # A mudou de preço às 10h30. C só foi reconferida. B e D, ausentes do lote, não foram tocadas.
    assert state["A"][1:] == (Decimal("80.00"), "none", at(10, 30), at(10, 30), at(10))
    assert state["C"][1:] == (Decimal("99.90"), "none", at(10, 30), at(10), at(10))
    assert state["B"][3] == at(10) and state["D"][3] == at(10)
    assert state["D"][2] == "coupon" and state["D"][4] is None
    series = rows(
        engine,
        "SELECT o.external_id, p.price, p.reason FROM discovery_price_observations p "
        "JOIN discovery_offers o ON o.id = p.offer_id ORDER BY o.external_id, p.observed_at",
    )
    assert series == [
        ("A", Decimal("100.00"), "first"), ("A", Decimal("80.00"), "changed"),
        ("B", Decimal("99.90"), "first"), ("C", Decimal("99.90"), "first"),
    ]
    vigent = rows(engine, "SELECT external_id FROM discovery_offers WHERE expires_at > :now ORDER BY 1", now=at(11))
    assert vigent == [("A",), ("C",), ("D",)]  # B vence exatamente às 11h00


def test_run_items_keep_one_reason_per_entry_and_reconcile_with_counts(engine):
    ingest(engine, example("batch-1"), at(10))
    items = rows(
        engine, "SELECT position, external_id, reason, offer_id IS NOT NULL FROM discovery_run_items ORDER BY 1",
    )
    assert [(p, e, r) for p, e, r, _ in items] == [
        (r["index"], r["external_id"], r["reason"]) for r in example("result-1")["results"]
    ]
    assert {r for _, _, r, linked in items if linked} == {"first", "conditional"}
    counts = rows(engine, "SELECT counts FROM discovery_runs")[0][0]
    assert counts == example("result-1")["counts"] and sum(counts.values()) == 12


def test_same_key_with_different_content_is_a_conflict_without_effect(engine):
    ingest(engine, example("batch-1"), at(10))
    before = snapshot(engine, STORED)
    changed = example("batch-1")
    changed["items"][0]["price"] = "1.00"
    with pytest.raises(DiscoveryError) as error:
        ingest(engine, changed, at(10, 5))
    assert (error.value.status_code, error.value.code, error.value.field) == (409, "run_conflict", "run_id")
    assert snapshot(engine, STORED) == before


def test_property_order_does_not_change_the_run_key_content(engine):
    ingest(engine, example("batch-1"), at(10))
    original = example("batch-1")
    reordered = {key: original[key] for key in reversed(list(original))}
    assert ingest(engine, reordered, at(10, 5)) == example("result-1")


def test_resending_whole_batch_under_a_new_key_is_safe(engine):
    ingest(engine, example("batch-1"), at(10))
    before = snapshot(engine, SERIES)
    result = ingest(engine, {**example("batch-1"), "run_id": "lote-1-reprocessado"}, at(10, 10))
    reasons = {r["external_id"]: r["reason"] for r in result["results"]}
    assert reasons["A"] == reasons["B"] == reasons["C"] == reasons["D"] == "duplicate"
    assert reasons["E"] == "ambiguous_listing" and reasons["G"] == "expired"
    assert snapshot(engine, SERIES) == before


def test_repeated_price_renews_the_check_without_history_or_change_shift(engine):
    ingest(engine, example("batch-1"), at(10))
    batch = {**example("batch-2"), "run_id": "repete", "items": [example("batch-2")["items"][1]]}  # C, mesmo preço
    assert ingest(engine, batch, at(10, 30))["results"][0]["reason"] == "unchanged"
    assert offers(engine)["C"][3:5] == (at(10, 30), at(10))
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 3


def test_stale_observation_does_not_overwrite_the_latest_one(engine):
    ingest(engine, example("batch-1"), at(10))
    ingest(engine, example("batch-2"), at(10, 30))
    late = {
        **example("batch-2"), "run_id": "atrasado",
        "items": [{**example("batch-2")["items"][0], "observed_at": "2027-01-15T10:15:00Z", "price": "70.00"}],
    }
    before = snapshot(engine, SERIES)
    assert ingest(engine, late, at(10, 40))["results"][0]["reason"] == "stale"
    assert snapshot(engine, SERIES) == before
    assert offers(engine)["A"][1] == Decimal("80.00")


def test_conditional_observation_after_series_keeps_history_and_marks_offer_conditional(engine):
    ingest(engine, example("batch-1"), at(10))
    late = {
        **example("batch-2"), "run_id": "cupom",
        "items": [{**example("batch-2")["items"][0], "condition": "pix", "price": "60.00"}],
    }
    assert ingest(engine, late, at(10, 30))["results"][0]["reason"] == "conditional"
    assert offers(engine)["A"][1:3] == (Decimal("60.00"), "pix")
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 3


def test_refused_later_entry_never_alters_an_existing_offer(engine):
    ingest(engine, example("batch-1"), at(10))
    before = snapshot(engine, SERIES)
    later = {
        **example("batch-2"), "run_id": "indisponivel",
        "items": [{**example("batch-2")["items"][0], "available": False}],
    }
    assert ingest(engine, later, at(10, 30))["results"][0]["reason"] == "unavailable"
    assert snapshot(engine, SERIES) == before


def test_ingestion_expiry_and_purge_never_touch_personal_tracking(engine):
    personal = snapshot(engine, PERSONAL_TABLES)
    ingest(engine, example("batch-1"), at(10))
    ingest(engine, example("batch-2"), at(10, 30))
    assert snapshot(engine, PERSONAL_TABLES) == personal
    purge(engine, at(12) + timedelta(days=30))
    assert rows(engine, "SELECT 1 FROM discovery_offers") == []
    assert snapshot(engine, PERSONAL_TABLES) == personal


def test_purge_uses_an_inclusive_cutoff_and_cascades_to_observations_and_runs(engine):
    ingest(engine, example("batch-1"), at(10))  # execução recebida às 10h00; B vence às 11h00
    ingest(engine, example("batch-2"), at(10, 30))
    # O corte é `agora - retenção`. Um segundo antes, nada vence.
    assert purge(engine, at(10) + RETENTION - timedelta(seconds=1)) == (0, 0)
    assert purge(engine, at(10) + RETENTION) == (0, 1)  # limite inclusivo: só a execução das 10h00 sai
    assert len(rows(engine, "SELECT 1 FROM discovery_runs")) == 1
    assert purge(engine, at(11) + RETENTION) == (1, 1)  # B (fim 11h00) e a execução das 10h30
    assert {row[0] for row in rows(engine, "SELECT external_id FROM discovery_offers")} == {"A", "C", "D"}
    assert rows(
        engine,
        "SELECT 1 FROM discovery_price_observations o JOIN discovery_offers f ON f.id = o.offer_id "
        "WHERE f.external_id = 'B'",
    ) == []
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 3
    assert purge(engine, at(12) + RETENTION) == (3, 0)  # A, C e D saem com as observações
    for table in STORED:
        assert rows(engine, f"SELECT 1 FROM {table}") == []


def test_a_purged_run_can_be_replayed_as_a_new_safe_execution(engine):
    ingest(engine, example("batch-1"), at(10))
    purge(engine, at(10) + RETENTION)
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []
    assert len(rows(engine, "SELECT 1 FROM discovery_offers")) == 4  # ainda vigentes, mesmo sem a execução
    result = ingest(engine, example("batch-1"), at(10, 5))
    assert result["counts"]["duplicate"] == 5 and "first" not in result["counts"]  # A, A2, B, C e D


def test_storage_failure_leaves_no_run_and_the_same_key_is_processed_later(engine, monkeypatch):
    original = repository.save_items

    def failing(*_args, **_kwargs):
        raise SQLAlchemyError("falha simulada")

    monkeypatch.setattr(repository, "save_items", failing)
    with pytest.raises(SQLAlchemyError):
        ingest(engine, example("batch-1"), at(10))
    for table in STORED:
        assert rows(engine, f"SELECT 1 FROM {table}") == []
    monkeypatch.setattr(repository, "save_items", original)
    assert ingest(engine, example("batch-1"), at(10)) == example("result-1")


def test_invalid_batch_is_refused_before_any_run_key_is_used(engine):
    bad = example("batch-1")
    bad["items"][0]["currency"] = "USD"
    with pytest.raises(DiscoveryError) as error:
        parse_batch(json.dumps(bad).encode())
    assert (error.value.code, error.value.field) == ("invalid_field", "items.0.currency")
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []


def test_retention_waits_for_a_batch_in_progress_instead_of_racing_it(engine):
    ingest(engine, example("batch-1"), at(10))
    finished = threading.Event()
    with Session(engine) as holder:
        holder.execute(select(func.pg_advisory_xact_lock(repository.WRITE_LOCK_KEY)))  # um lote em andamento
        worker = threading.Thread(target=lambda: (purge(engine, at(12) + RETENTION), finished.set()))
        worker.start()
        time.sleep(0.7)
        assert not finished.is_set()  # a retenção espera o lote
        assert len(rows(engine, "SELECT 1 FROM discovery_offers")) == 4
        holder.rollback()  # o lote termina e libera o lock
    worker.join(timeout=10)
    assert finished.is_set() and rows(engine, "SELECT 1 FROM discovery_offers") == []


def test_nul_in_a_text_field_is_refused_before_the_database(engine):
    bad = example("batch-1")
    bad["items"][0]["title"] = "a\u0000b"
    with pytest.raises(DiscoveryError) as error:
        ingest(engine, bad, at(10))
    assert (error.value.status_code, error.value.field) == (422, "items.0.title")
    assert rows(engine, "SELECT 1 FROM discovery_runs") == []


def test_periodic_cleanup_removes_old_discovery_data_and_nothing_personal(engine, monkeypatch):
    from app.research.cleanup import purge_database

    old = json.loads(json.dumps(example("batch-1")).replace("2027-01-15", "2026-01-01"))
    ingest(engine, old, datetime(2026, 1, 1, 10, tzinfo=UTC))  # bem no passado do relógio real
    ingest(engine, example("batch-2"), at(10, 30))  # vence em 2027, ainda dentro da retenção
    personal = tuple(PERSONAL_TABLES[:7])
    before = snapshot(engine, personal)
    assert all(count >= 1 for count, _ in before.values())  # a semente cobre cada tabela pessoal
    monkeypatch.setenv("DISCOVERY_RETENTION_DAYS", "7")
    purge_database()
    assert rows(engine, "SELECT 1 FROM discovery_runs WHERE run_id = 'lote-1'") == []  # execução antiga saiu
    assert {r[0] for r in rows(engine, "SELECT external_id FROM discovery_offers")} == {"A", "C"}  # B e D de 2026 saíram
    assert snapshot(engine, personal) == before
