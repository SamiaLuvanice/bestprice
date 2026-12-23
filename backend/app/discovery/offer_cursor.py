"""Cursor opaco da lista de ofertas: última chave, ordem e resumo dos filtros (spec 0089).

Não é assinado: adulterar só muda o ponto de leitura de dados que a pessoa já pode ver. Por isso
cada valor é validado antes de chegar ao banco.
"""

import base64
import hashlib
import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from app.discovery.errors import invalid_cursor
from app.discovery.offer_schemas import ListQuery

MAX_CURSOR_CHARS = 512
type Key = tuple[object, ...]


def _instant(value: str) -> datetime:
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        raise ValueError("instante sem fuso")
    return moment.astimezone(UTC)


def _amount(value: str) -> Decimal:
    if not re.fullmatch(r"-?[0-9]{1,10}\.[0-9]{2}", value):
        raise ValueError("valor inválido")
    return Decimal(value)


KEY_PARSERS: dict[str, tuple[Callable[[str], object], ...]] = {
    "recent": (_instant, UUID),
    "price_asc": (_amount, UUID),
    "price_desc": (_amount, UUID),
    "opportunity": (("0", "1").index, _amount, _instant, UUID),
}


def _fingerprint(query: ListQuery, source: str) -> str:
    filters = [source, query.q, query.category, str(query.min_price), str(query.max_price)]
    return hashlib.sha256(json.dumps(filters).encode()).hexdigest()[:16]


def encode_cursor(query: ListQuery, source: str, key: Key) -> str:
    document = {
        "sort": query.sort, "filters": _fingerprint(query, source),
        "key": [value.isoformat() if isinstance(value, datetime) else str(value) for value in key],
    }
    raw = json.dumps(document, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor: str, query: ListQuery, source: str) -> Key:
    try:
        if len(cursor) > MAX_CURSOR_CHARS:
            raise ValueError("cursor longo demais")
        document = json.loads(base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True))
        if (document["sort"], document["filters"]) != (query.sort, _fingerprint(query, source)):
            raise ValueError("cursor de outra consulta")
        parsers = KEY_PARSERS[query.sort]
        return tuple(parse(value) for parse, value in zip(parsers, document["key"], strict=True))
    # JSON fora do formato esperado aparece como tipo, chave ou atributo inexistente.
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        raise invalid_cursor() from None
