"""Fonte fictícia: os lotes de exemplo da spec 0084, deslocados no tempo (spec 0087).

As datas dos exemplos são fixas. Todos os instantes andam juntos para que a última observação caia
na âncora; intervalos e validades relativas não mudam. A mesma âncora gera sempre o mesmo conteúdo.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

from app.discovery.schemas import Batch, parse_instant

INSTANT_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
INSTANT_FIELDS = ("observed_at", "expires_at")


class SourceUnavailable(Exception):
    """A fonte não pôde ser lida ou não segue o contrato."""


def _shift(item: dict, delta: timedelta) -> dict:
    moved = {
        name: (parse_instant(item[name]) + delta).strftime(INSTANT_FORMAT)
        for name in INSTANT_FIELDS if item[name] is not None
    }
    return {**item, **moved}


def load_batches(directory: Path | None, execution_id: str, anchor: datetime) -> list[Batch]:
    if directory is None:
        raise SourceUnavailable
    try:
        documents = [
            Batch.model_validate(json.loads(path.read_text(encoding="utf-8"))).model_dump()
            for path in sorted(directory.glob("batch-*.json"))
        ]
    except (OSError, ValueError):  # ValidationError e JSONDecodeError são ValueError
        raise SourceUnavailable from None
    if not documents:
        raise SourceUnavailable
    latest = max(parse_instant(item["observed_at"]) for document in documents for item in document["items"])
    delta = anchor - latest
    return [
        Batch.model_validate({
            **document, "run_id": f"{execution_id}-{number}",
            "items": [_shift(item, delta) for item in document["items"]],
        })
        for number, document in enumerate(documents, start=1)
    ]
