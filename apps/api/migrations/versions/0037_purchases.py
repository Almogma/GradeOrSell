"""what several copies cost together"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"
TABLES = ("purchases", "purchase_shares")


def _workspace(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["workspace_id"],
        ["workspaces.id"],
        name=op.f(f"fk_{table}_workspace_id_workspaces"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "purchases",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("total", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("acquired_on", sa.Date()),
        sa.Column("source", sa.String(length=160), nullable=False),
        sa.Column("method", sa.String(length=10), nullable=False),
        sa.Column("copies", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("total >= 0", name=op.f("ck_purchases_not_negative")),
        sa.CheckConstraint("method IN ('value', 'equal')", name=op.f("ck_purchases_method")),
        _workspace("purchases"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_purchases")),
        sa.UniqueConstraint("id", "workspace_id", name=op.f("uq_purchases_id_workspace_id")),
    )
    op.create_index(
        op.f("ix_purchases_workspace_id_created_at"), "purchases", ["workspace_id", "created_at"]
    )
    op.create_table(
        "purchase_shares",
        sa.Column("purchase_id", sa.Uuid(), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("filled", JSONB(), nullable=False),
        sa.CheckConstraint("amount >= 0", name=op.f("ck_purchase_shares_not_negative")),
        sa.ForeignKeyConstraint(
            ["purchase_id", "workspace_id"],
            ["purchases.id", "purchases.workspace_id"],
            name=op.f("fk_purchase_shares_purchase_id_workspace_id_purchases"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["owned_card_id", "workspace_id"],
            ["owned_cards.id", "owned_cards.workspace_id"],
            name=op.f("fk_purchase_shares_owned_card_id_workspace_id_owned_cards"),
            ondelete="CASCADE",
        ),
        _workspace("purchase_shares"),
        sa.PrimaryKeyConstraint("purchase_id", "owned_card_id", name=op.f("pk_purchase_shares")),
    )
    op.create_index(op.f("ix_purchase_shares_owned_card_id"), "purchase_shares", ["owned_card_id"])
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )


def downgrade() -> None:
    # The copies keep the prices that a purchase gave them.
    op.drop_table("purchase_shares")
    op.drop_table("purchases")
