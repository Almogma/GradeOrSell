"""price targets"""

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0025"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"
KINDS = "'price', 'graded', 'gain', 'advice', 'source', 'server'"


def allow_kinds(kinds: str) -> None:
    op.drop_constraint(op.f("ck_alerts_kind"), "alerts")
    op.create_check_constraint(op.f("ck_alerts_kind"), "alerts", f"kind IN ({kinds})")


def upgrade() -> None:
    op.create_table(
        "price_targets",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("direction", sa.String(length=5), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reached_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "direction IN ('above', 'below')", name=op.f("ck_price_targets_direction")
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_price_targets_positive")),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_price_targets_variant_id_card_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_price_targets_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("workspace_id", "variant_id", name=op.f("pk_price_targets")),
    )
    op.create_index(op.f("ix_price_targets_variant_id"), "price_targets", ["variant_id"])
    op.execute("ALTER TABLE price_targets ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON price_targets "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )
    allow_kinds(f"{KINDS}, 'target'")


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind = 'target'")
    allow_kinds(KINDS)
    op.drop_table("price_targets")
