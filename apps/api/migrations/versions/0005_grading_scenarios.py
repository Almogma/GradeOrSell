"""grading scenarios"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "grading_scenarios",
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("inputs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owned_card_id"],
            ["owned_cards.id"],
            name=op.f("fk_grading_scenarios_owned_card_id_owned_cards"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_grading_scenarios_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("owned_card_id", name=op.f("pk_grading_scenarios")),
    )
    op.create_index(
        op.f("ix_grading_scenarios_workspace_id_updated_at"),
        "grading_scenarios",
        ["workspace_id", "updated_at"],
        unique=False,
    )
    op.execute("ALTER TABLE grading_scenarios ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON grading_scenarios "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_grading_scenarios_workspace_id_updated_at"), table_name="grading_scenarios"
    )
    op.drop_table("grading_scenarios")
