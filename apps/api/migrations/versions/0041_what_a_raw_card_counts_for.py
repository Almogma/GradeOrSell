"""keep beside each price what the raw card sold for, where that can be compared

The value of a card is then the sales when the price is far above them. Filled by the worker.
"""

import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("price_products", sa.Column("sold", sa.Numeric(19, 4)))
    op.add_column(
        "price_products",
        sa.Column("sold_mixes_prints", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("price_products", "sold_mixes_prints")
    op.drop_column("price_products", "sold")
