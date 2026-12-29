"""one summary for each day, and the newest that each destination got"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "daily_summaries",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("contents", postgresql.JSONB(), nullable=False),
        sa.Column("listed", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_daily_summaries_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("workspace_id", "day", name=op.f("pk_daily_summaries")),
    )
    op.execute("ALTER TABLE daily_summaries ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON daily_summaries "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )
    op.add_column("message_destinations", sa.Column("summary_day", sa.Date()))


def downgrade() -> None:
    op.drop_column("message_destinations", "summary_day")
    op.drop_table("daily_summaries")
