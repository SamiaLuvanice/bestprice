"""Limite de pedidos por minuto do serviço, em janela deslizante persistida no PostgreSQL."""

import math
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.discovery.errors import rate_limited
from app.discovery.models import DiscoveryRequestAttempt

WINDOW = timedelta(minutes=1)
LIMITER_LOCK_KEY = 8_620_001


def check_and_record(session: Session, now: datetime, limit: int) -> None:
    """Registra o pedido ou recusa com 429. Recusas não contam, então o Retry-After continua verdadeiro."""
    session.execute(select(func.pg_advisory_xact_lock(LIMITER_LOCK_KEY)))
    session.execute(delete(DiscoveryRequestAttempt).where(DiscoveryRequestAttempt.attempted_at <= now - WINDOW))
    recent = list(session.scalars(
        select(DiscoveryRequestAttempt.attempted_at)
        .where(DiscoveryRequestAttempt.attempted_at > now - WINDOW)
        .order_by(DiscoveryRequestAttempt.attempted_at),
    ))
    if len(recent) >= limit:
        session.rollback()
        frees_at = recent[len(recent) - limit] + WINDOW
        raise rate_limited(max(1, math.ceil((frees_at - now).total_seconds())))
    session.add(DiscoveryRequestAttempt(attempted_at=now))
    session.commit()
