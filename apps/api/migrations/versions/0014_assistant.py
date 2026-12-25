"""assistant questions"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "assistant_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.String(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("answer", sa.String(), nullable=False),
        sa.Column("failure", sa.String(length=32), nullable=True),
        sa.Column("lookups", postgresql.JSONB(), nullable=False),
        sa.Column("unsupported", postgresql.JSONB(), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('waiting', 'answered', 'failed')",
            name=op.f("ck_assistant_questions_status"),
        ),
        sa.CheckConstraint(
            "(status = 'failed') = (failure IS NOT NULL)",
            name=op.f("ck_assistant_questions_failure"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_assistant_questions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_assistant_questions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assistant_questions")),
    )
    op.create_index(
        op.f("ix_assistant_questions_workspace_id_user_id_created_at"),
        "assistant_questions",
        ["workspace_id", "user_id", "created_at"],
    )
    op.create_index(
        op.f("ix_assistant_questions_conversation_id"), "assistant_questions", ["conversation_id"]
    )
    op.execute("ALTER TABLE assistant_questions ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON assistant_questions "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def downgrade() -> None:
    op.drop_table("assistant_questions")
