"""Index price_history by (product_id, price) so MIN/MAX per product read one index end.

Revision ID: 20261202pricextremes
Revises: 20261122sessionabs
"""

from alembic import op

revision = "20261202pricextremes"
down_revision = "20261122sessionabs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Spec 0066: the dashboard cards' minimum and maximum stop scanning the whole history.
    op.create_index("ix_price_history_product_price", "price_history", ["product_id", "price"])


def downgrade() -> None:
    op.drop_index("ix_price_history_product_price", table_name="price_history")
