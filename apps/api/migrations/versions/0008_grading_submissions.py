"""grading submissions"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "grading_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("company", sa.String(length=20), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("service_level", sa.String(length=80), nullable=False),
        sa.Column("tracking_out", sa.String(length=80), nullable=False),
        sa.Column("tracking_back", sa.String(length=80), nullable=False),
        sa.Column("submitted_on", sa.Date(), nullable=True),
        sa.Column("expected_on", sa.Date(), nullable=True),
        sa.Column("completed_on", sa.Date(), nullable=True),
        sa.Column("actual_cost", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("notes", sa.String(length=4000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('under_review', 'ready', 'shipped', "
            "'received', 'grading', 'completed', 'returned')",
            name=op.f("ck_grading_submissions_status"),
        ),
        sa.CheckConstraint("actual_cost >= 0", name=op.f("ck_grading_submissions_not_negative")),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_grading_submissions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grading_submissions")),
        sa.UniqueConstraint(
            "id", "workspace_id", name=op.f("uq_grading_submissions_id_workspace_id")
        ),
    )
    op.create_index(
        op.f("ix_grading_submissions_workspace_id_created_at"),
        "grading_submissions",
        ["workspace_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "grading_submission_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=True),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column(
            "assumptions", postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True
        ),
        sa.Column("condition_before", sa.String(length=20), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("grade", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column("grade_label", sa.String(length=40), nullable=False),
        sa.Column("certification_number", sa.String(length=40), nullable=False),
        sa.CheckConstraint(
            "CASE WHEN outcome = 'graded' THEN grade IS NOT NULL OR grade_label <> '' "
            "ELSE grade IS NULL AND grade_label = '' "
            "AND certification_number = '' END",
            name=op.f("ck_grading_submission_items_graded_has_grade"),
        ),
        sa.CheckConstraint(
            "outcome IN ('pending', 'graded', 'not_graded')",
            name=op.f("ck_grading_submission_items_outcome"),
        ),
        sa.CheckConstraint(
            "grade BETWEEN 1 AND 10 AND grade * 2 = trunc(grade * 2)",
            name=op.f("ck_grading_submission_items_grade"),
        ),
        sa.ForeignKeyConstraint(
            ["owned_card_id"],
            ["owned_cards.id"],
            name=op.f("fk_grading_submission_items_owned_card_id_owned_cards"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["submission_id", "workspace_id"],
            ["grading_submissions.id", "grading_submissions.workspace_id"],
            name="fk_grading_submission_items_submission",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_grading_submission_items_variant_id_card_variants"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_grading_submission_items_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_grading_submission_items")),
        sa.UniqueConstraint(
            "submission_id",
            "owned_card_id",
            name=op.f("uq_grading_submission_items_submission_id_owned_card_id"),
        ),
    )
    op.create_index(
        op.f("ix_grading_submission_items_owned_card_id"),
        "grading_submission_items",
        ["owned_card_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_grading_submission_items_variant_id"),
        "grading_submission_items",
        ["variant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_grading_submission_items_workspace_id_outcome"),
        "grading_submission_items",
        ["workspace_id", "outcome"],
        unique=False,
    )
    for table in ("grading_submissions", "grading_submission_items"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_grading_submission_items_workspace_id_outcome"),
        table_name="grading_submission_items",
    )
    op.drop_index(
        op.f("ix_grading_submission_items_variant_id"), table_name="grading_submission_items"
    )
    op.drop_index(
        op.f("ix_grading_submission_items_owned_card_id"), table_name="grading_submission_items"
    )
    op.drop_table("grading_submission_items")
    op.drop_index(
        op.f("ix_grading_submissions_workspace_id_created_at"), table_name="grading_submissions"
    )
    op.drop_table("grading_submissions")
