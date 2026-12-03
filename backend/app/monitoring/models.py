"""Operational state of the monitoring worker (spec 0067)."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

HEARTBEAT_STATUSES = ("ok", "waiting_integration", "failed")


class WorkerHeartbeat(Base):
    """Last finished cycle per worker; one row per worker name, overwritten each cycle."""

    __tablename__ = "worker_heartbeats"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    cycle_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cycle_finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    listings_checked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
