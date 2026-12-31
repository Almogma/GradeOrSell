"""weekly offers, what each ranking left out, and records that nobody changes"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

# A row that goes with its product is deleted by the trigger of the foreign key, one level deeper.
REFUSE = """
CREATE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' AND pg_trigger_depth() > 1 THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION '% is a record of the past and is never changed', TG_TABLE_NAME
        USING ERRCODE = 'integrity_constraint_violation';
END $$
"""


def upgrade() -> None:
    op.create_table(
        "price_offers",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("week", sa.Date(), nullable=False),
        sa.Column("low", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_price_offers_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("product_id", "week", name=op.f("pk_price_offers")),
    )
    op.create_index(op.f("ix_price_offers_week"), "price_offers", ["week"])
    op.create_table(
        "market_rankings",
        sa.Column("ranked_on", sa.Date(), nullable=False),
        sa.Column("game_slug", sa.String(), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("method", sa.Integer(), nullable=False),
        sa.Column("priced_on", sa.Date()),
        sa.Column("considered", sa.Integer(), nullable=False),
        sa.Column("ranked", sa.Integer(), nullable=False),
        sa.Column("left_out", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint(
            "ranked_on", "game_slug", "language", name=op.f("pk_market_rankings")
        ),
    )
    op.execute(REFUSE)
    op.execute(
        "CREATE TRIGGER never_changed BEFORE UPDATE OR DELETE ON market_records "
        "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER never_changed ON market_records")
    op.execute("DROP FUNCTION refuse_change()")
    op.drop_table("market_rankings")
    op.drop_table("price_offers")
