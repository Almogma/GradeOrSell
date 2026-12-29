"""graded sales from a source"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def owned_by_workspace(table: str) -> list[sa.Constraint]:
    return [
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f(f"fk_{table}_variant_id_card_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f(f"fk_{table}_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
    ]


def isolate(table: str) -> None:
    op.create_index(op.f(f"ix_{table}_variant_id"), table, ["variant_id"])
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY workspace_isolation ON {table} USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def upgrade() -> None:
    op.add_column(
        "sales", sa.Column("provider", sa.String(length=20), server_default="", nullable=False)
    )
    op.create_table(
        "dismissed_sales",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        *owned_by_workspace("dismissed_sales"),
        sa.PrimaryKeyConstraint(
            "workspace_id", "variant_id", "url", name=op.f("pk_dismissed_sales")
        ),
    )
    isolate("dismissed_sales")
    op.create_table(
        "sale_links",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("doubt", sa.String(length=12), server_default="", nullable=False),
        sa.Column("entry", postgresql.JSONB()),
        sa.Column("candidates", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("is_manual", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('automatic', 'confirmed', 'review', 'none')",
            name=op.f("ck_sale_links_status"),
        ),
        sa.CheckConstraint(
            "(entry IS NOT NULL) = (status IN ('automatic', 'confirmed'))",
            name=op.f("ck_sale_links_linked_has_entry"),
        ),
        sa.CheckConstraint("doubt IN ('', 'price')", name=op.f("ck_sale_links_doubt")),
        *owned_by_workspace("sale_links"),
        sa.PrimaryKeyConstraint("workspace_id", "variant_id", name=op.f("pk_sale_links")),
    )
    isolate("sale_links")


def downgrade() -> None:
    op.execute("DELETE FROM sales WHERE provider <> ''")
    op.drop_table("sale_links")
    op.drop_table("dismissed_sales")
    op.drop_column("sales", "provider")
