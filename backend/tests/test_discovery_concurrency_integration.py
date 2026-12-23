"""Lotes simultâneos em PostgreSQL real (spec 0086): sem duplicatas nem erros de integridade."""

import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from tests.discovery_support import at, example, ingest, migrated_engine, rows

WORKERS = 6


@pytest.fixture
def engine(monkeypatch):
    engine = migrated_engine(monkeypatch)
    yield engine
    engine.dispose()


def run_together(engine, documents, now):
    """Dispara todos os lotes ao mesmo tempo, liberados por uma barreira."""
    barrier = threading.Barrier(len(documents))

    def send(document):
        barrier.wait(timeout=10)
        return ingest(engine, document, now)

    with ThreadPoolExecutor(max_workers=len(documents)) as pool:
        return [future.result(timeout=60) for future in [pool.submit(send, d) for d in documents]]


def single(run_id, **changes):
    entry = {**example("batch-1")["items"][0], **changes}
    return {**example("batch-1"), "run_id": run_id, "items": [entry]}


def test_simultaneous_requests_with_the_same_key_make_one_run(engine):
    results = run_together(engine, [example("batch-1")] * WORKERS, at(10))
    assert all(result == example("result-1") for result in results)
    assert len(rows(engine, "SELECT 1 FROM discovery_runs")) == 1
    assert len(rows(engine, "SELECT 1 FROM discovery_offers")) == 4
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 3
    assert len(rows(engine, "SELECT 1 FROM discovery_run_items")) == 12


def test_different_keys_with_the_same_identity_and_instant_make_one_first(engine):
    documents = [single(f"concorrente-{n}") for n in range(WORKERS)]
    results = run_together(engine, documents, at(10))
    reasons = Counter(result["results"][0]["reason"] for result in results)
    assert reasons == {"first": 1, "duplicate": WORKERS - 1}
    assert len(rows(engine, "SELECT 1 FROM discovery_offers")) == 1
    assert len(rows(engine, "SELECT 1 FROM discovery_price_observations")) == 1
    assert len(rows(engine, "SELECT 1 FROM discovery_runs")) == WORKERS


def test_different_instants_for_one_identity_keep_the_latest_and_a_coherent_series(engine):
    documents = [
        single(
            f"instante-{n}", observed_at=f"2027-01-15T10:{n * 10:02d}:00Z", price=f"{100 - n}.00",
            external_id=f"A{n}",
        )
        for n in range(WORKERS)
    ]
    results = run_together(engine, documents, at(11))
    reasons = Counter(result["results"][0]["reason"] for result in results)
    assert reasons["first"] == 1 and set(reasons) <= {"first", "changed", "stale"}
    offer = rows(engine, "SELECT price, last_observed_at, external_id FROM discovery_offers")
    assert offer == [(Decimal("95.00"), at(10, 50), "A5")]  # o instante mais recente vence, qualquer que seja a ordem
    series = rows(engine, "SELECT observed_at, reason FROM discovery_price_observations ORDER BY observed_at")
    assert len(series) == reasons["first"] + reasons["changed"]
    assert len({observed for observed, _ in series}) == len(series)
    assert [reason for _, reason in series].count("first") == 1 and series[0][1] == "first"
    assert series[-1][0] == at(10, 50)
