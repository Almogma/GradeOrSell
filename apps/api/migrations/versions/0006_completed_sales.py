"""completed sales"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "sales",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("sold_on", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("condition", sa.String(length=20), nullable=True),
        sa.Column("grading_company", sa.String(length=20), nullable=True),
        sa.Column("grade", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column("marketplace", sa.String(length=80), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "kind IN ('completed_sale', 'auction_result', 'best_offer_confirmed')",
            name=op.f("ck_sales_kind"),
        ),
        sa.CheckConstraint(
            "CASE WHEN grading_company IS NULL THEN grade IS NULL AND condition IS NOT NULL "
            "ELSE grade IS NOT NULL AND condition IS NULL END",
            name=op.f("ck_sales_raw_or_graded"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_sales_amount")),
        sa.ForeignKeyConstraint(
            ["variant_id"], ["card_variants.id"], name=op.f("fk_sales_variant_id_card_variants")
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_sales_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sales")),
    )
    op.create_index(
        op.f("ix_sales_variant_id_sold_on"), "sales", ["variant_id", "sold_on"], unique=False
    )
    op.create_index(
        "uq_sales_url",
        "sales",
        ["workspace_id", "variant_id", "url"],
        unique=True,
        postgresql_where=sa.text("url <> ''"),
    )
    op.execute("ALTER TABLE sales ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY workspace_isolation ON sales USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def downgrade() -> None:
    op.drop_index("uq_sales_url", table_name="sales", postgresql_where=sa.text("url <> ''"))
    op.drop_index(op.f("ix_sales_variant_id_sold_on"), table_name="sales")
    op.drop_table("sales")
