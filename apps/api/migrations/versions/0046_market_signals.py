"""how the cards of the market stand"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None


def product_of(table: str) -> sa.Constraint:
    return sa.ForeignKeyConstraint(
        ["product_id"],
        ["price_products.id"],
        name=op.f(f"fk_{table}_product_id_price_products"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "market_signals",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("ranked_on", sa.Date(), nullable=False),
        sa.Column("method", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("facts", postgresql.JSONB(), nullable=False),
        sa.Column("character", sa.String(), nullable=False),
        sa.Column("jumped", sa.Boolean(), nullable=False),
        sa.Column("price", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("week_ago", sa.Numeric(precision=19, scale=4)),
        sa.Column("month_ago", sa.Numeric(precision=19, scale=4)),
        product_of("market_signals"),
        sa.PrimaryKeyConstraint("product_id", name=op.f("pk_market_signals")),
    )
    op.create_index(op.f("ix_market_signals_score"), "market_signals", ["score"])
    op.create_table(
        "market_records",
        sa.Column("ranked_on", sa.Date(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("price", sa.Numeric(precision=19, scale=4), nullable=False),
        product_of("market_records"),
        sa.PrimaryKeyConstraint("ranked_on", "product_id", name=op.f("pk_market_records")),
    )
    op.create_index(op.f("ix_market_records_product_id"), "market_records", ["product_id"])


def downgrade() -> None:
    op.drop_table("market_records")
    op.drop_table("market_signals")
