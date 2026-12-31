"""single completed sales of the open market, with their original records"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_sales",
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("external_id", sa.String(length=200), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("marketplace", sa.String(length=80), nullable=False),
        sa.Column("listing_id", sa.String(length=80), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("sold_on", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("list_price", sa.Numeric(precision=19, scale=4)),
        sa.Column("is_accepted_offer", sa.Boolean()),
        sa.Column("shipping", sa.Numeric(precision=19, scale=4)),
        sa.Column("buyer_premium", sa.Numeric(precision=19, scale=4)),
        sa.Column("condition", sa.String(length=20)),
        sa.Column("grading_company", sa.String(length=20)),
        sa.Column("grade", sa.Numeric(precision=4, scale=1)),
        sa.Column("sale_format", sa.String(length=12), nullable=False),
        sa.Column("held_back", sa.String(length=20)),
        sa.Column("record", postgresql.JSONB(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_market_sales_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("provider", "external_id", name=op.f("pk_market_sales")),
    )
    op.create_index(
        op.f("ix_market_sales_product_id_sold_on"), "market_sales", ["product_id", "sold_on"]
    )
    op.create_table(
        "market_sale_searches",
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("product_number", sa.String(length=40), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("found", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("provider", "product_number", name=op.f("pk_market_sale_searches")),
    )
    op.create_index(op.f("ix_market_sale_searches_asked_at"), "market_sale_searches", ["asked_at"])


def downgrade() -> None:
    op.drop_table("market_sale_searches")
    op.drop_table("market_sales")
