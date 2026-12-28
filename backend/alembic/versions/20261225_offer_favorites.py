"""Store the offers each account saved (spec 0091).

Revision ID: 20261225offerfavorites
Revises: 20261223discoveryexec
"""

import sqlalchemy as sa

from alembic import op

revision = "20261225offerfavorites"
down_revision = "20261223discoveryexec"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "offer_favorites",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        # Sem FK: a oferta sai na retenção e o favorito continua até a pessoa removê-lo.
        sa.Column("offer_id", sa.Uuid(), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id", "offer_id"),
    )
    op.execute("ALTER TABLE public.offer_favorites ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # Apaga os favoritos de todas as contas. Ofertas e acompanhamentos não dependem deles.
    op.drop_table("offer_favorites")
