"""prices of any card that a user waits for"""

import sqlalchemy as sa
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"
KINDS = "'price', 'graded', 'gain', 'advice', 'source', 'server', 'target', 'buy'"
WITHOUT_CARD = "'source', 'server', 'buy'"


def _limit(kinds: str, without_card: str) -> None:
    for name in ("ck_alerts_kind", "ck_alerts_has_subject"):
        op.drop_constraint(op.f(name), "alerts", type_="check")
    op.create_check_constraint(op.f("ck_alerts_kind"), "alerts", f"kind IN ({kinds})")
    op.create_check_constraint(
        op.f("ck_alerts_has_subject"),
        "alerts",
        f"(kind IN ({without_card})) = (owned_card_id IS NULL)",
    )


def upgrade() -> None:
    op.create_table(
        "watches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("grade", sa.String(length=3), nullable=False),
        sa.Column("direction", sa.String(length=5), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reached_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("grade IN ('raw', '10')", name=op.f("ck_watches_grade")),
        sa.CheckConstraint("direction IN ('above', 'below')", name=op.f("ck_watches_direction")),
        sa.CheckConstraint("amount > 0", name=op.f("ck_watches_positive")),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_watches_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_watches_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_watches")),
        sa.UniqueConstraint(
            "workspace_id",
            "product_id",
            "grade",
            name=op.f("uq_watches_workspace_id_product_id_grade"),
        ),
    )
    op.create_index(op.f("ix_watches_product_id"), "watches", ["product_id"])
    op.execute("ALTER TABLE watches ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY workspace_isolation ON watches USING (workspace_id = {CURRENT_WORKSPACE})"
    )
    _limit(f"{KINDS}, 'watch'", f"{WITHOUT_CARD}, 'watch'")


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind = 'watch'")
    _limit(KINDS, WITHOUT_CARD)
    op.drop_table("watches")
