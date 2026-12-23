"""Persistência da ingestão de ofertas (spec 0086).

De propósito, nenhuma tabela aqui referencia usuários, produtos, histórico oficial, alertas ou
notificações: uma oferta de terceiro nunca se mistura ao acompanhamento pessoal.
"""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class DiscoveryRun(Base):
    """Uma execução recebida. `(source, run_id)` é a chave de repetição."""

    __tablename__ = "discovery_runs"
    __table_args__ = (
        UniqueConstraint("source", "run_id", name="uq_discovery_run_key"),
        Index("ix_discovery_runs_received_at", "received_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    counts: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), nullable=False)


class DiscoveryOffer(Base):
    """Oferta = publicação + vendedor + variante, com os fatos da observação aceita mais recente."""

    __tablename__ = "discovery_offers"
    __table_args__ = (
        UniqueConstraint("source", "listing_id", "seller_id", "variant", name="uq_discovery_offer_identity"),
        CheckConstraint("price > 0", name="ck_discovery_offer_price_positive"),
        CheckConstraint("reference_price IS NULL OR reference_price > 0", name="ck_discovery_offer_reference_positive"),
        CheckConstraint("currency = 'BRL'", name="ck_discovery_offer_currency"),
        CheckConstraint("expires_at > last_observed_at", name="ck_discovery_offer_validity"),
        Index("ix_discovery_offers_expires_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    listing_id: Mapped[str] = mapped_column(String(64), nullable=False)
    seller_id: Mapped[str] = mapped_column(String(64), nullable=False)
    variant: Mapped[str] = mapped_column(String(64), nullable=False)
    external_id: Mapped[str] = mapped_column(String(64), nullable=False)
    campaign_id: Mapped[str] = mapped_column(String(64), nullable=False)
    catalog_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    destination: Mapped[str] = mapped_column(String(2048), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    reference_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shipping: Mapped[str] = mapped_column(String(16), nullable=False)
    condition: Mapped[str] = mapped_column(String(16), nullable=False)
    available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evidence: Mapped[str] = mapped_column(String(16), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Última consulta aceita (renovada até por preço repetido) e última mudança de preço comparável.
    last_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("discovery_runs.id", ondelete="SET NULL"), nullable=True,
    )


class DiscoveryPriceObservation(Base):
    """Série comparável: só a primeira observação e cada mudança de preço."""

    __tablename__ = "discovery_price_observations"
    __table_args__ = (
        UniqueConstraint("offer_id", "observed_at", name="uq_discovery_observation_instant"),
        CheckConstraint("price > 0", name="ck_discovery_observation_price_positive"),
        CheckConstraint("reason IN ('first', 'changed')", name="ck_discovery_observation_reason"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("discovery_offers.id", ondelete="CASCADE"), nullable=False,
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("discovery_runs.id", ondelete="SET NULL"), nullable=True,
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(16), nullable=False)


class DiscoveryRunItem(Base):
    """Resultado de uma entrada: guarda a razão, inclusive das recusadas."""

    __tablename__ = "discovery_run_items"
    __table_args__ = (CheckConstraint("position >= 0", name="ck_discovery_run_item_position"),)

    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("discovery_runs.id", ondelete="CASCADE"), primary_key=True,
    )
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    external_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    offer_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("discovery_offers.id", ondelete="SET NULL"), nullable=True,
    )


class DiscoveryExecution(Base):
    """Coleta de uma janela, que agrupa os lotes de uma origem. `(source, window_start)` é a chave."""

    __tablename__ = "discovery_executions"
    __table_args__ = (
        UniqueConstraint("source", "window_start", name="uq_discovery_execution_window"),
        UniqueConstraint("execution_id", name="uq_discovery_execution_id"),
        CheckConstraint(
            "status IN ('running', 'succeeded', 'partial', 'failed')", name="ck_discovery_execution_status",
        ),
        Index("ix_discovery_executions_started_at", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    execution_id: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Vencido com a execução em andamento, indica que o processo caiu e a janela pode ser retomada.
    lease_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    batches_total: Mapped[int] = mapped_column(Integer, nullable=False)
    batches: Mapped[list] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), nullable=False)
    error: Mapped[str | None] = mapped_column(String(32), nullable=True)


class DiscoveryRequestAttempt(Base):
    """Pedido autenticado que contou para o limite por minuto do serviço."""

    __tablename__ = "discovery_request_attempts"
    __table_args__ = (Index("ix_discovery_request_attempts_attempted_at", "attempted_at"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
