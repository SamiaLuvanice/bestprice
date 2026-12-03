import argparse
import logging
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import exists, or_, select
from sqlalchemy.orm import Session

from app.db import create_database_engine
from app.errors import ApiError
from app.monitoring.models import WorkerHeartbeat
from app.monitoring.settings import load_monitoring_settings
from app.products.locking import ListingBusy, listing_lock
from app.products.models import Product, TrackedProduct
from app.products.routes import build_marketplace_client
from app.products.service import record_failed_attempt, refresh_tracking

logger = logging.getLogger(__name__)


# Failures that point at an unexpected payload shape rather than a transient condition.
_DATA_ERRORS = (KeyError, ValueError, TypeError, AttributeError, ArithmeticError)


def _attempt(session: Session, source: object, product_id: object, user_id: object, tracking_id: object, now: datetime | None) -> int:
    """Run one listing attempt; any failure is contained so the cycle continues."""
    started = now or datetime.now(UTC)
    try:
        # Non-blocking lock: a listing busy elsewhere is already being refreshed.
        refresh_tracking(session, user_id, tracking_id, source, now=now, lock_wait_seconds=0)
        return 1
    except ListingBusy:
        return 0
    except ApiError as exc:
        if exc.code not in {"refresh_not_due", "tracking_inactive", "resource_not_found"}:
            logger.warning("Consulta do anúncio falhou: produto=%s codigo=%s", product_id, exc.code)
            return 1
        return 0
    except Exception as exc:  # noqa: BLE001 - isolate each listing; never abort the cycle
        # Log only identifiers and the exception type: messages may carry upstream payload.
        logger.warning("Falha inesperada ao consultar anúncio: produto=%s tipo=%s", product_id, type(exc).__name__)
        session.rollback()
        _record_unexpected_failure(session.get_bind(), product_id, exc, started)
        return 1
    finally:
        session.rollback()


def _record_unexpected_failure(bind: object, product_id: object, error: Exception, started: datetime) -> None:
    """Record the failure under the listing lock, never over an attempt newer than this one."""
    status = "invalid_response" if isinstance(error, _DATA_ERRORS) else "temporary_error"
    try:
        with Session(bind) as clean:
            external_id = clean.scalar(select(Product.external_id).where(Product.id == product_id))
            if external_id is None:
                return
            with listing_lock(clean, external_id, wait_seconds=0):
                product = clean.scalar(
                    select(Product).where(Product.id == product_id).execution_options(populate_existing=True)
                )
                attempted = product.last_attempt_at
                if attempted is not None and attempted.tzinfo is None:
                    attempted = attempted.replace(tzinfo=UTC)
                if attempted is not None and attempted >= started:
                    # A success (or another attempt) already recorded a newer state.
                    return
                record_failed_attempt(product, status, started)
                clean.commit()
    except ListingBusy:
        logger.info("Falha não registrada: anúncio em uso por outra consulta: produto=%s", product_id)
    except Exception as exc:  # noqa: BLE001 - isolate each listing; never abort the cycle
        logger.error("Não foi possível registrar a falha: produto=%s tipo=%s", product_id, type(exc).__name__)


def _attempt_in_session(bind: object, source: object, task: tuple[object, object, object], now: datetime | None) -> int:
    with Session(bind) as session:
        return _attempt(session, source, *task, now)


def run_cycle(session: Session, source: object, *, limit: int | None = None, now: datetime | None = None) -> int:
    """Attempt each due, actively tracked publication at most once in this cycle."""
    settings = load_monitoring_settings()
    limit = settings.batch_limit if limit is None else limit
    if limit < 1 or limit > 100:
        raise ValueError("limit deve estar entre 1 e 100")
    instant = now or datetime.now(UTC)
    due_ids = session.scalars(
        select(Product.id).where(
            or_(Product.next_check_at.is_(None), Product.next_check_at <= instant),
            exists().where(TrackedProduct.product_id == Product.id, TrackedProduct.active.is_(True)),
        ).order_by(Product.next_check_at, Product.id).limit(limit)
    ).all()
    tasks = []
    for product_id in due_ids:
        tracked = session.scalar(select(TrackedProduct).where(
            TrackedProduct.product_id == product_id, TrackedProduct.active.is_(True),
        ).order_by(TrackedProduct.id).limit(1))
        if tracked is None:
            continue
        tasks.append((product_id, tracked.user_id, tracked.id))
    if settings.max_concurrency == 1:
        return sum(_attempt(session, source, *task, now) for task in tasks)
    bind = session.get_bind()
    session.rollback()
    with ThreadPoolExecutor(max_workers=settings.max_concurrency) as pool:
        return sum(pool.map(lambda task: _attempt_in_session(bind, source, task, now), tasks))


HEARTBEAT_NAME = "monitoring"


@dataclass(frozen=True)
class CycleResult:
    status: str
    heartbeat_recorded: bool


def _record_heartbeat(bind: object, started: datetime, finished: datetime, status: str, checked: int) -> bool:
    """Overwrite the worker's single heartbeat row; a failure here never stops the worker."""
    try:
        with Session(bind) as session:
            session.merge(WorkerHeartbeat(
                name=HEARTBEAT_NAME, cycle_started_at=started, cycle_finished_at=finished,
                status=status, listings_checked=checked,
            ))
            session.commit()
        return True
    except Exception as exc:  # noqa: BLE001 - readiness reports the stale heartbeat instead
        logger.error("Não foi possível registrar o heartbeat do worker: tipo=%s", type(exc).__name__)
        return False


def run_once(bind: object, *, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> str:
    """Run one monitoring cycle and record its outcome: ok, waiting_integration or failed."""
    return run_once_recorded(bind, clock=clock).status


def run_once_recorded(bind: object, *, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> CycleResult:
    """Like run_once, also telling whether the heartbeat was written."""
    started = clock()
    checked = 0
    try:
        source = build_marketplace_client()
        with Session(bind) as session:
            checked = run_cycle(session, source)
        logger.info("Ciclo de monitoramento: %d anúncio(s) consultado(s)", checked)
        status = "ok"
    except ApiError as exc:
        # Flag off or OAuth variables missing: nothing to do yet. Any other code (e.g. operator
        # account not authorized with the flag on) needs action and is a failed cycle.
        if exc.code == "integration_not_configured":
            logger.warning("Monitoramento aguardando integração autorizada")
            status = "waiting_integration"
        else:
            logger.warning("Integração indisponível para o ciclo: codigo=%s", exc.code)
            status = "failed"
    except Exception as exc:  # noqa: BLE001 - recorded as a failed cycle; the loop continues
        # Only the type: messages may carry connection strings or upstream payload.
        logger.error("Ciclo de monitoramento falhou: tipo=%s", type(exc).__name__)
        status = "failed"
    recorded = _record_heartbeat(bind, started, clock(), status, checked)
    return CycleResult(status, recorded)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Worker de monitoramento de preços")
    parser.add_argument("--once", action="store_true", help="executa um único ciclo e termina")
    args = parser.parse_args(argv)
    if args.once:
        result = run_once_recorded(create_database_engine())
        return 0 if result.status != "failed" and result.heartbeat_recorded else 1
    settings = load_monitoring_settings()
    bind = create_database_engine()
    while True:
        run_once_recorded(bind)
        time.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    sys.exit(main())
