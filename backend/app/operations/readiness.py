"""Operational readiness of the database, migrations and monitoring worker (spec 0067).

Run as ``python -m app.operations.readiness``: prints a JSON report without secrets and exits
0 when every signal is healthy, 1 on any alert and 2 when the thresholds are invalid.
"""

import argparse
import json
import logging
import os
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import exists, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import create_database_engine
from app.monitoring.models import WorkerHeartbeat
from app.monitoring.worker import HEARTBEAT_NAME
from app.products.models import Product, TrackedProduct

logger = logging.getLogger(__name__)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@dataclass(frozen=True)
class ReadinessSettings:
    worker_max_age_seconds: int
    max_check_delay_seconds: int
    max_consecutive_failures: int


def _integer(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} deve ser um número inteiro") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} deve estar entre {minimum} e {maximum}")
    return value


def load_readiness_settings() -> ReadinessSettings:
    return ReadinessSettings(
        worker_max_age_seconds=_integer("OPS_WORKER_MAX_AGE_SECONDS", 900, 60, 86400),
        max_check_delay_seconds=_integer("OPS_MAX_CHECK_DELAY_SECONDS", 7200, 60, 604800),
        max_consecutive_failures=_integer("OPS_MAX_CONSECUTIVE_FAILURES", 3, 1, 100),
    )


def code_migration_head() -> str:
    """Head revision of the migrations shipped with the running code."""
    return ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()


def _utc(instant: datetime) -> datetime:
    # SQLite (tests) returns naive values; PostgreSQL returns aware UTC instants.
    return instant.replace(tzinfo=UTC) if instant.tzinfo is None else instant.astimezone(UTC)


def _iso(instant: datetime) -> str:
    return _utc(instant).isoformat().replace("+00:00", "Z")


def _active_tracking():
    return exists().where(TrackedProduct.product_id == Product.id, TrackedProduct.active.is_(True))


def _guarded(session: Session, name: str, check: Callable[[], dict]) -> dict:
    """Run one signal in a savepoint: a missing table (pending migration) fails only that signal."""
    try:
        with session.begin_nested():
            return check()
    except SQLAlchemyError as exc:
        logger.warning("Sinal %s não pôde ser lido: tipo=%s", name, type(exc).__name__)
        return {"status": "failed", "error": type(exc).__name__}


def _migrations(session: Session, expected_head: str) -> dict:
    try:
        with session.begin_nested():
            applied = session.scalar(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError:
        applied = None
    return {"status": "ok" if applied == expected_head else "failed", "applied": applied, "expected": expected_head}


def _worker(session: Session, settings: ReadinessSettings, now: datetime) -> dict:
    beat = session.get(WorkerHeartbeat, HEARTBEAT_NAME)
    if beat is None:
        return {"status": "failed", "last_status": None, "last_cycle_finished_at": None, "age_seconds": None}
    age = int((now - _utc(beat.cycle_finished_at)).total_seconds())
    healthy = age <= settings.worker_max_age_seconds and beat.status != "failed"
    return {
        "status": "ok" if healthy else "failed",
        "last_status": beat.status,
        "last_cycle_finished_at": _iso(beat.cycle_finished_at),
        "age_seconds": age,
        "listings_checked": beat.listings_checked,
    }


def _check_delay(session: Session, settings: ReadinessSettings, now: datetime) -> dict:
    """Overdue checks; paused (reported, not an alert) while the worker awaits the integration."""
    limit = now - timedelta(seconds=settings.max_check_delay_seconds)
    overdue, oldest = session.execute(
        select(func.count(Product.id), func.min(Product.next_check_at)).where(
            Product.next_check_at.is_not(None),
            Product.next_check_at < limit,
            _active_tracking(),
        )
    ).one()
    delay = int((now - _utc(oldest)).total_seconds()) if oldest is not None else 0
    status = "ok" if overdue == 0 else "failed"
    beat = session.get(WorkerHeartbeat, HEARTBEAT_NAME)
    if status == "failed" and beat is not None and beat.status == "waiting_integration":
        status = "paused"
    return {"status": status, "overdue_products": overdue, "max_delay_seconds": delay}


def _integration(session: Session, settings: ReadinessSettings) -> dict:
    failing = session.scalar(
        select(func.count(Product.id)).where(
            Product.failure_count >= settings.max_consecutive_failures, _active_tracking(),
        )
    )
    return {"status": "ok" if failing == 0 else "failed", "failing_products": failing}


def evaluate_readiness(
    bind: Engine, settings: ReadinessSettings, *, now: datetime | None = None, expected_head: str | None = None,
) -> dict:
    instant = now or datetime.now(UTC)
    report = {"checked_at": _iso(instant), "thresholds": asdict(settings)}
    try:
        with Session(bind) as session:
            session.execute(text("SELECT 1"))
            signals = {
                "database": {"status": "ok"},
                "migrations": _migrations(session, expected_head or code_migration_head()),
                "worker": _guarded(session, "worker", lambda: _worker(session, settings, instant)),
                "check_delay": _guarded(session, "check_delay", lambda: _check_delay(session, settings, instant)),
                "integration": _guarded(session, "integration", lambda: _integration(session, settings)),
            }
    except SQLAlchemyError as exc:
        # Connection errors can carry host, user and password: log only the type.
        logger.warning("Checagem de prontidão sem banco: tipo=%s", type(exc).__name__)
        signals = {"database": {"status": "failed"}}
    healthy = all(signal["status"] != "failed" for signal in signals.values())
    return {"status": "ok" if healthy else "alert", **report, "signals": signals}


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    argparse.ArgumentParser(description="Checagem de prontidão operacional").parse_args(argv)
    try:
        settings = load_readiness_settings()
    except ValueError as exc:
        print(f"Configuração inválida: {exc}", file=sys.stderr)
        return 2
    try:
        bind = create_database_engine()
    except RuntimeError:
        logger.warning("Checagem de prontidão sem banco: configuração ausente")
        report = {
            "status": "alert", "checked_at": _iso(datetime.now(UTC)), "thresholds": asdict(settings),
            "signals": {"database": {"status": "failed"}},
        }
    else:
        report = evaluate_readiness(bind, settings)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
