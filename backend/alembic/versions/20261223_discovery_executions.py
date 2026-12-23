"""Store discovery executions per source and window (spec 0087).

Revision ID: 20261223discoveryexec
Revises: 20261222discoveryingest
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261223discoveryexec"
down_revision = "20261222discoveryingest"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discovery_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("execution_id", sa.String(48), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("batches_total", sa.Integer(), nullable=False),
        sa.Column("batches", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("error", sa.String(32), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source", "window_start", name="uq_discovery_execution_window"),
        sa.UniqueConstraint("execution_id", name="uq_discovery_execution_id"),
        sa.CheckConstraint(
            "status IN ('running', 'succeeded', 'partial', 'failed')", name="ck_discovery_execution_status",
        ),
    )
    op.create_index("ix_discovery_executions_started_at", "discovery_executions", ["started_at"])
    op.execute("ALTER TABLE public.discovery_executions ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("discovery_executions")
