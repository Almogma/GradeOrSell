"""product pictures"""

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "price_products", sa.Column("picture_url", sa.String(), server_default="", nullable=False)
    )
    # The source writes the same address into its file. This only saves waiting for the next one.
    op.execute(
        "UPDATE price_products SET picture_url = "
        "'https://tcgplayer-cdn.tcgplayer.com/product/' || split_part(external_id, ':', 1) "
        "|| '_200w.jpg' WHERE provider = 'tcgcsv'"
    )


def downgrade() -> None:
    op.drop_column("price_products", "picture_url")
