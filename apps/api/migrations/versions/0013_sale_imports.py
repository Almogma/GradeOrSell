"""sale imports"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "sale_imports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("added", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_sale_imports_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sale_imports")),
    )
    op.create_index(
        op.f("ix_sale_imports_workspace_id_created_at"),
        "sale_imports",
        ["workspace_id", "created_at"],
    )
    op.execute("ALTER TABLE sale_imports ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON sale_imports "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )
    op.add_column("sales", sa.Column("import_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_sales_import_id_sale_imports"),
        "sales",
        "sale_imports",
        ["import_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(op.f("ix_sales_import_id"), "sales", ["import_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_sales_import_id"), table_name="sales")
    op.drop_constraint(op.f("fk_sales_import_id_sale_imports"), "sales", type_="foreignkey")
    op.drop_column("sales", "import_id")
    op.drop_index(op.f("ix_sale_imports_workspace_id_created_at"), table_name="sale_imports")
    op.drop_table("sale_imports")
