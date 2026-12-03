"""Record the monitoring worker's last cycle for operational readiness (spec 0067).

Revision ID: 20261203workerheartbeat
Revises: 20261202pricextremes
"""

import sqlalchemy as sa

from alembic import op

revision = "20261203workerheartbeat"
down_revision = "20261202pricextremes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_heartbeats",
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("cycle_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cycle_finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("listings_checked", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("name"),
    )
    op.execute("ALTER TABLE public.worker_heartbeats ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # Só estado operacional; nenhum dado de negócio é perdido.
    op.drop_table("worker_heartbeats")
