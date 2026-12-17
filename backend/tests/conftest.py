"""Dublê padrão do limitador de login para os testes HTTP.

Desde a spec 0057 o login reserva cada tentativa no PostgreSQL (pg_advisory_xact_lock), o que
não existe no SQLite em memória usado pelos testes HTTP de outras funcionalidades. Esses
testes só precisam entrar; o limite de login é verificado nos testes test_login_*, que usam
o dublê abaixo (contrato HTTP) ou o PostgresLoginLimiter real (integração).

ATENÇÃO: o fixture abaixo é autouse e injeta o dublê em TODOS os testes. Um teste de
integração em PostgreSQL que deva exercitar o limite de verdade precisa sobrescrever
`app.dependency_overrides[get_login_limiter] = PostgresLoginLimiter` no próprio fixture ou
teste; sem isso, ele roda contra o dublê e não verifica reserva, lock nem contagem.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime

import pytest
from sqlalchemy.orm import Session

from app.auth.login_limiter import LoginRateLimited
from app.auth.routes import get_login_limiter
from app.auth.settings import LoginSettings
from app.main import app


@dataclass
class FakeLoginLimiter:
    """Registra reservas e sucessos; recusa tudo quando `retry_after_seconds` está definido."""

    retry_after_seconds: int | None = None
    reservations: list[tuple[str, str | None, datetime]] = field(default_factory=list)
    successes: list[tuple[int, str, str]] = field(default_factory=list)

    def reserve(
        self, _session: Session, source_key: str, account_key: str | None, now: datetime, _settings: LoginSettings,
    ) -> int:
        if self.retry_after_seconds is not None:
            raise LoginRateLimited(self.retry_after_seconds)
        self.reservations.append((source_key, account_key, now))
        return len(self.reservations)

    def record_success(self, _session: Session, reservation_id: int, source_key: str, account_key: str) -> None:
        self.successes.append((reservation_id, source_key, account_key))


@pytest.fixture(autouse=True)
def login_limiter() -> Iterator[FakeLoginLimiter]:
    limiter = FakeLoginLimiter()
    app.dependency_overrides[get_login_limiter] = lambda: limiter
    try:
        yield limiter
    finally:
        app.dependency_overrides.pop(get_login_limiter, None)


_PRICE_NOTICE = "\n\nPreços mencionados são valores não verificados."
_GLOBAL_WARNING = "R$ 100 e R$ 120. Todos os preços não foram verificados."


@pytest.fixture(params=[
    ("Estoque confirmado. Preço de R$ 100.", "Estoque confirmado. Preço de R$ 100." + _PRICE_NOTICE),
    ("Estoque não confirmado. Preço de R$ 100.", "Estoque não confirmado. Preço de R$ 100." + _PRICE_NOTICE),
    (
        "Oferta A por R$ 100 (não verificado). Oferta B por R$ 120.",
        "Oferta A por R$ 100 (não verificado). Oferta B por R$ 120 (não verificado).",
    ),
    (_GLOBAL_WARNING, _GLOBAL_WARNING),
    ("Estoque não confirmado. Preço confirmado de R$ 100.", None),
], ids=["stock", "unknown-stock", "partial", "global", "blocked"])
def price_response(request):
    return request.param
