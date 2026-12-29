"""printings that could be worth buying, whoever owns them"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_sets",
        sa.Column("game_slug", sa.String(length=40), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("set_name", sa.String(), nullable=False),
        sa.Column("external_key", sa.String(length=200)),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_slug"], ["games.slug"], name=op.f("fk_market_sets_game_slug_games")
        ),
        sa.PrimaryKeyConstraint("game_slug", "language", "set_name", name=op.f("pk_market_sets")),
    )
    op.create_table(
        "market_cards",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("entry", postgresql.JSONB(), nullable=False),
        sa.Column("ten_estimate", sa.Numeric(precision=19, scale=4)),
        sa.Column("facts", postgresql.JSONB()),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_market_cards_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("product_id", name=op.f("pk_market_cards")),
    )
    op.create_index(op.f("ix_market_cards_checked_at"), "market_cards", ["checked_at"])


def downgrade() -> None:
    op.drop_table("market_cards")
    op.drop_table("market_sets")
