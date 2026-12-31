"""how the prices of all cards moved"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "market_heat",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("measured_on", sa.Date(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("characters", postgresql.JSONB(), nullable=False),
        sa.Column("day", sa.Numeric(precision=12, scale=6)),
        sa.Column("week", sa.Numeric(precision=12, scale=6)),
        sa.Column("month", sa.Numeric(precision=12, scale=6)),
        sa.Column("quarter", sa.Numeric(precision=12, scale=6)),
        sa.Column("place", sa.Numeric(precision=5, scale=2)),
        sa.Column("state", sa.String(length=10)),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_market_heat_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("product_id", name=op.f("pk_market_heat")),
    )


def downgrade() -> None:
    op.drop_table("market_heat")
