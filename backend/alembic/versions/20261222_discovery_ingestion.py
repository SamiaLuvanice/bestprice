"""Store discovery batches, offers and the comparable price series (spec 0086).

Revision ID: 20261222discoveryingest
Revises: 20261203workerheartbeat
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261222discoveryingest"
down_revision = "20261203workerheartbeat"
branch_labels = None
depends_on = None

TABLES = (
    "discovery_runs", "discovery_offers", "discovery_price_observations",
    "discovery_run_items", "discovery_request_attempts",
)


def upgrade() -> None:
    op.create_table(
        "discovery_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("counts", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "run_id", name="uq_discovery_run_key"),
    )
    op.create_index("ix_discovery_runs_received_at", "discovery_runs", ["received_at"])
    op.create_table(
        "discovery_offers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("listing_id", sa.String(64), nullable=False),
        sa.Column("seller_id", sa.String(64), nullable=False),
        sa.Column("variant", sa.String(64), nullable=False),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("campaign_id", sa.String(64), nullable=False),
        sa.Column("catalog_id", sa.String(64), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("category", sa.String(80), nullable=False),
        sa.Column("image_url", sa.String(2048), nullable=True),
        sa.Column("destination", sa.String(2048), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("reference_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("shipping", sa.String(16), nullable=False),
        sa.Column("condition", sa.String(16), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False),
        sa.Column("evidence", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_changed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["last_run_id"], ["discovery_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "listing_id", "seller_id", "variant", name="uq_discovery_offer_identity"),
        sa.CheckConstraint("price > 0", name="ck_discovery_offer_price_positive"),
        sa.CheckConstraint("reference_price IS NULL OR reference_price > 0", name="ck_discovery_offer_reference_positive"),
        sa.CheckConstraint("currency = 'BRL'", name="ck_discovery_offer_currency"),
        sa.CheckConstraint("expires_at > last_observed_at", name="ck_discovery_offer_validity"),
    )
    op.create_index("ix_discovery_offers_expires_at", "discovery_offers", ["expires_at"])
    op.create_table(
        "discovery_price_observations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(16), nullable=False),
        sa.ForeignKeyConstraint(["offer_id"], ["discovery_offers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["run_id"], ["discovery_runs.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("offer_id", "observed_at", name="uq_discovery_observation_instant"),
        sa.CheckConstraint("price > 0", name="ck_discovery_observation_price_positive"),
        sa.CheckConstraint("reason IN ('first', 'changed')", name="ck_discovery_observation_reason"),
    )
    op.create_table(
        "discovery_run_items",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(32), nullable=False),
        sa.Column("offer_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["discovery_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["offer_id"], ["discovery_offers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("run_id", "position"),
        sa.CheckConstraint("position >= 0", name="ck_discovery_run_item_position"),
    )
    op.create_table(
        "discovery_request_attempts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("attempted_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_discovery_request_attempts_attempted_at", "discovery_request_attempts", ["attempted_at"])
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # Remove só as estruturas novas. Nada do acompanhamento pessoal depende delas.
    for table in reversed(TABLES):
        op.drop_table(table)
