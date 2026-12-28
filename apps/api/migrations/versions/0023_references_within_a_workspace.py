"""references within a workspace, and sessions that their user can see"""

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

# Targets of the references below. "owned_cards" has this already.
TARGETS = ("import_jobs", "import_rows", "sale_imports", "card_images", "condition_assessments")

# table, column, table it refers to, what happens when that row goes
WITHIN_WORKSPACE = (
    ("card_acquisitions", "owned_card_id", "owned_cards", "CASCADE"),
    ("grading_scenarios", "owned_card_id", "owned_cards", "CASCADE"),
    ("alerts", "owned_card_id", "owned_cards", "CASCADE"),
    ("recommendations", "owned_card_id", "owned_cards", "CASCADE"),
    ("grading_submission_items", "owned_card_id", "owned_cards", "SET NULL"),
    ("assessed_sides", "assessment_id", "condition_assessments", "CASCADE"),
    ("assessed_sides", "image_id", "card_images", "SET NULL"),
    ("import_rows", "job_id", "import_jobs", "CASCADE"),
    ("owned_cards", "import_row_id", "import_rows", "SET NULL"),
    ("sales", "import_id", "sale_imports", "CASCADE"),
)
OF_MEMBERS = ("message_destinations", "assistant_questions")


def upgrade() -> None:
    for table in TARGETS:
        op.create_unique_constraint(
            op.f(f"uq_{table}_id_workspace_id"), table, ["id", "workspace_id"]
        )
    for table, column, target, action in WITHIN_WORKSPACE:
        name = op.f(f"fk_{table}_{column}_{target}")
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(
            name,
            table,
            target,
            [column, "workspace_id"],
            ["id", "workspace_id"],
            # Without the column, it would empty the workspace too.
            ondelete=f"SET NULL ({column})" if action == "SET NULL" else action,
        )
    for table in OF_MEMBERS:
        op.drop_constraint(op.f(f"fk_{table}_user_id_users"), table, type_="foreignkey")
        op.create_foreign_key(
            op.f(f"fk_{table}_workspace_id_workspace_members"),
            table,
            "workspace_members",
            ["workspace_id", "user_id"],
            ["workspace_id", "user_id"],
            ondelete="CASCADE",
        )

    # The default fills the sessions that are open now.
    op.add_column(
        "user_sessions",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
    )
    op.add_column(
        "user_sessions",
        sa.Column("user_agent", sa.String(length=300), server_default="", nullable=False),
    )
    op.create_unique_constraint(op.f("uq_user_sessions_id"), "user_sessions", ["id"])


def downgrade() -> None:
    op.drop_column("user_sessions", "user_agent")
    op.drop_column("user_sessions", "id")
    for table in OF_MEMBERS:
        op.drop_constraint(
            op.f(f"fk_{table}_workspace_id_workspace_members"), table, type_="foreignkey"
        )
        op.create_foreign_key(
            op.f(f"fk_{table}_user_id_users"),
            table,
            "users",
            ["user_id"],
            ["id"],
            ondelete="CASCADE",
        )
    for table, column, target, action in WITHIN_WORKSPACE:
        name = op.f(f"fk_{table}_{column}_{target}")
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, target, [column], ["id"], ondelete=action)
    for table in TARGETS:
        op.drop_constraint(op.f(f"uq_{table}_id_workspace_id"), table, type_="unique")
