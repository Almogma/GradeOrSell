"""how often prices are asked for, and how many copies were graded, by day"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "price_update_plan",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("every_hours", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_price_update_plan_one_row")),
        sa.CheckConstraint(
            "every_hours IN (1, 3, 6, 12, 24)", name=op.f("ck_price_update_plan_every_hours")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_update_plan")),
    )
    op.create_table(
        "population_days",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("graded", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id", "variant_id"],
            ["sale_links.workspace_id", "sale_links.variant_id"],
            name=op.f("fk_population_days_workspace_id_sale_links"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "workspace_id", "variant_id", "day", name=op.f("pk_population_days")
        ),
    )
    op.execute("ALTER TABLE population_days ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON population_days "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def downgrade() -> None:
    op.drop_table("population_days")
    op.drop_table("price_update_plan")
