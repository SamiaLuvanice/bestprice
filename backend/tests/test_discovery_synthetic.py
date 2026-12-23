"""Fonte fictícia da execução (spec 0087): os exemplos da 0084 deslocados para o instante da execução."""

from datetime import UTC, datetime

import pytest

from app.discovery.rules import Current, evaluate, identity
from app.discovery.synthetic import SourceUnavailable, load_batches
from tests.discovery_support import EXAMPLES, example

ANCHOR = datetime(2026, 12, 23, 17, 0, 1, tzinfo=UTC)


def test_shifted_batches_reproduce_the_contract_counts_at_the_execution_instant():
    first, second = load_batches(EXAMPLES, "exec", ANCHOR)
    assert [first.run_id, second.run_id] == ["exec-1", "exec-2"]
    one = evaluate(first.items, ANCHOR, {})
    assert one.counts == example("result-1")["counts"]
    state = {
        key: Current(update.entry.observed_instant, update.series_price) for key, update in one.offers.items()
    }
    assert {identity(entry) for entry in second.items} <= set(state)
    assert evaluate(second.items, ANCHOR, state).counts == example("result-2")["counts"]


def test_the_latest_observation_lands_on_the_anchor_and_intervals_are_kept():
    first, second = load_batches(EXAMPLES, "exec", ANCHOR)
    assert second.items[0].observed_instant == ANCHOR
    assert (ANCHOR - first.items[0].observed_instant).total_seconds() == 1800
    assert (first.items[0].expires_instant - ANCHOR).total_seconds() == 5400
    assert first.items[8].expires_at is None


def test_the_same_anchor_yields_identical_content():
    dump = [batch.model_dump() for batch in load_batches(EXAMPLES, "exec", ANCHOR)]
    assert dump == [batch.model_dump() for batch in load_batches(EXAMPLES, "exec", ANCHOR)]


@pytest.mark.parametrize("content", [None, "{", "[]", '{"version": 1}'])
def test_missing_or_invalid_source_is_unavailable(tmp_path, content):
    if content is not None:
        (tmp_path / "batch-1.json").write_text(content, encoding="utf-8")
    with pytest.raises(SourceUnavailable):
        load_batches(tmp_path, "exec", ANCHOR)


def test_unconfigured_directory_is_unavailable():
    with pytest.raises(SourceUnavailable):
        load_batches(None, "exec", ANCHOR)
