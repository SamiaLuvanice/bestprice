"""Cursor por data e identificador, comum a produtos, histórico, notificações e favoritos."""

import base64
import uuid
from datetime import UTC, datetime

import pytest

from app.errors import ApiError
from app.pagination import decode_cursor, encode_cursor

ROW = uuid.UUID(int=7)


def test_cursor_keeps_the_microseconds():
    moment = datetime(2027, 1, 15, 10, 30, 0, 123457, tzinfo=UTC)
    assert decode_cursor(encode_cursor(moment, ROW)) == (moment, ROW)


def test_cursor_issued_before_the_move_is_still_valid():
    """Valor gerado pelo código anterior à spec 0101 (AC02)."""
    issued = "MjAyNy0wMS0xNVQxMDozMDowMC4xMjM0NTcrMDA6MDB8MDAwMDAwMDAtMDAwMC0wMDAwLTAwMDAtMDAwMDAwMDAwMDA3"
    moment = datetime(2027, 1, 15, 10, 30, 0, 123457, tzinfo=UTC)
    assert decode_cursor(issued) == (moment, ROW)
    assert encode_cursor(moment, ROW) == issued


@pytest.mark.parametrize("moment", [
    "2027-01-15T10:30:00",  # sem fuso
    "0001-01-01T00:00:00+14:00", "9999-12-31T23:59:59-10:00",  # datas válidas que não cabem em UTC
])
def test_date_that_is_not_an_instant_is_an_invalid_cursor(moment):
    raw = base64.urlsafe_b64encode(f"{moment}|{ROW}".encode()).decode().rstrip("=")
    with pytest.raises(ApiError) as refused:
        decode_cursor(raw)
    assert (refused.value.status_code, refused.value.code) == (422, "validation_error")
