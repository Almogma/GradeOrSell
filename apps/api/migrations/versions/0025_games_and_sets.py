"""what is special about a game, and which cards a set has"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # catalog/games.py describes the games now.
    op.drop_column("games", "options")
    # Filled in by the next update of the prices.
    op.add_column(
        "price_products", sa.Column("card_key", sa.String(), nullable=False, server_default="")
    )
    op.add_column(
        "price_products", sa.Column("traits", JSONB(), nullable=False, server_default="{}")
    )
    op.add_column("price_products", sa.Column("released_on", sa.Date()))
    op.create_index(
        op.f("ix_price_products_game_slug_language_set_name"),
        "price_products",
        ["game_slug", "language", "set_name"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_price_products_game_slug_language_set_name"), "price_products")
    op.drop_column("price_products", "released_on")
    op.drop_column("price_products", "traits")
    op.drop_column("price_products", "card_key")
    empty = '{"rarities": [], "editions": [], "finishes": [], "artworks": []}'
    op.add_column("games", sa.Column("options", JSONB(), nullable=False, server_default=empty))
    op.alter_column("games", "options", server_default=None)
