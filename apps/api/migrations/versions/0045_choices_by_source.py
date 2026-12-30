"""what a person chose, for each source"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def create(
    table: str, *columns: sa.Column[object], constraint: sa.Constraint | None = None
) -> None:
    op.create_table(
        table,
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        *columns,
        *([constraint] if constraint is not None else []),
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
        sa.PrimaryKeyConstraint("workspace_id", "variant_id", "provider", name=op.f(f"pk_{table}")),
    )
    op.create_index(op.f(f"ix_{table}_variant_id"), table, ["variant_id"])
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY workspace_isolation ON {table} USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def upgrade() -> None:
    create(
        "price_choices",
        sa.Column("product_id", sa.Uuid()),
        constraint=sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_price_choices_product_id_price_products"),
            ondelete="CASCADE",
        ),
    )
    op.create_index(op.f("ix_price_choices_product_id"), "price_choices", ["product_id"])
    create("sale_choices", sa.Column("entry", postgresql.JSONB()))
    op.execute(
        "INSERT INTO price_choices (workspace_id, variant_id, provider, product_id) "
        "SELECT workspace_id, variant_id, provider, product_id FROM price_matches WHERE is_manual"
    )
    op.execute(
        "INSERT INTO sale_choices (workspace_id, variant_id, provider, entry) "
        "SELECT workspace_id, variant_id, provider, entry FROM sale_links WHERE is_manual"
    )


def downgrade() -> None:
    op.drop_table("sale_choices")
    op.drop_table("price_choices")
