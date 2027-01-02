"""Operational readiness of the database and migrations (specs 0067 and 0101).

Run as ``python -m app.operations.readiness``: prints a JSON report without secrets and exits
0 when every signal is healthy and 1 on any alert.
"""

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import create_database_engine

logger = logging.getLogger(__name__)

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def code_migration_head() -> str:
    """Head revision of the migrations shipped with the running code."""
    return ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()


def _iso(instant: datetime) -> str:
    return instant.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _migrations(session: Session, expected_head: str) -> dict:
    try:
        with session.begin_nested():
            applied = session.scalar(text("SELECT version_num FROM alembic_version"))
    except SQLAlchemyError:
        applied = None
    return {"status": "ok" if applied == expected_head else "failed", "applied": applied, "expected": expected_head}


def evaluate_readiness(bind: Engine, *, now: datetime | None = None, expected_head: str | None = None) -> dict:
    try:
        with Session(bind) as session:
            session.execute(text("SELECT 1"))
            signals = {
                "database": {"status": "ok"},
                "migrations": _migrations(session, expected_head or code_migration_head()),
            }
    except SQLAlchemyError as exc:
        # Connection errors can carry host, user and password: log only the type.
        logger.warning("Checagem de prontidão sem banco: tipo=%s", type(exc).__name__)
        signals = {"database": {"status": "failed"}}
    healthy = all(signal["status"] == "ok" for signal in signals.values())
    return {"status": "ok" if healthy else "alert", "checked_at": _iso(now or datetime.now(UTC)), "signals": signals}


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr)
    argparse.ArgumentParser(description="Checagem de prontidão operacional").parse_args(argv)
    try:
        bind = create_database_engine()
    except RuntimeError:
        logger.warning("Checagem de prontidão sem banco: configuração ausente")
        report = {
            "status": "alert", "checked_at": _iso(datetime.now(UTC)),
            "signals": {"database": {"status": "failed"}},
        }
    else:
        report = evaluate_readiness(bind)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
