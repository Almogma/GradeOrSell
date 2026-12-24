"""card photos and assessments"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Without a workspace set, the comparison is with NULL and no private row is visible.
CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_unique_constraint(
        op.f("uq_owned_cards_id_workspace_id"), "owned_cards", ["id", "workspace_id"]
    )
    op.create_table(
        "card_images",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("side", sa.String(length=5), nullable=False),
        sa.Column("storage_key", sa.String(length=200), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("side IN ('front', 'back')", name=op.f("ck_card_images_side")),
        sa.ForeignKeyConstraint(
            ["owned_card_id", "workspace_id"],
            ["owned_cards.id", "owned_cards.workspace_id"],
            name="fk_card_images_owned_card",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_images_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_images")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_card_images_storage_key")),
    )
    op.create_index(
        op.f("ix_card_images_owned_card_id"), "card_images", ["owned_card_id"], unique=False
    )
    op.create_table(
        "condition_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("method", sa.String(length=40), nullable=False),
        sa.Column("corners", sa.String(length=10), nullable=True),
        sa.Column("edges", sa.String(length=10), nullable=True),
        sa.Column("surface", sa.String(length=10), nullable=True),
        sa.Column("notes", sa.String(length=2000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "corners IN ('clean', 'minor', 'major')", name=op.f("ck_condition_assessments_corners")
        ),
        sa.CheckConstraint(
            "edges IN ('clean', 'minor', 'major')", name=op.f("ck_condition_assessments_edges")
        ),
        sa.CheckConstraint(
            "surface IN ('clean', 'minor', 'major')", name=op.f("ck_condition_assessments_surface")
        ),
        sa.ForeignKeyConstraint(
            ["owned_card_id", "workspace_id"],
            ["owned_cards.id", "owned_cards.workspace_id"],
            name="fk_condition_assessments_owned_card",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_condition_assessments_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_condition_assessments")),
    )
    op.create_index(
        op.f("ix_condition_assessments_owned_card_id_created_at"),
        "condition_assessments",
        ["owned_card_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "assessed_sides",
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("side", sa.String(length=5), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("image_id", sa.Uuid(), nullable=True),
        sa.Column("card_format", sa.String(length=20), nullable=False),
        sa.Column("border_top", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("border_right", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("border_bottom", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("border_left", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.CheckConstraint("side IN ('front', 'back')", name=op.f("ck_assessed_sides_side")),
        sa.CheckConstraint(
            "num_nonnulls(border_top, border_right, border_bottom, border_left) IN (0, 4)",
            name=op.f("ck_assessed_sides_all_borders_or_none"),
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["condition_assessments.id"],
            name=op.f("fk_assessed_sides_assessment_id_condition_assessments"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["image_id"],
            ["card_images.id"],
            name=op.f("fk_assessed_sides_image_id_card_images"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_assessed_sides_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("assessment_id", "side", name=op.f("pk_assessed_sides")),
    )
    op.create_index(
        op.f("ix_assessed_sides_image_id"), "assessed_sides", ["image_id"], unique=False
    )

    for table in ("card_images", "condition_assessments", "assessed_sides"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_assessed_sides_image_id"), table_name="assessed_sides")
    op.drop_table("assessed_sides")
    op.drop_index(
        op.f("ix_condition_assessments_owned_card_id_created_at"),
        table_name="condition_assessments",
    )
    op.drop_table("condition_assessments")
    op.drop_index(op.f("ix_card_images_owned_card_id"), table_name="card_images")
    op.drop_table("card_images")
    op.drop_constraint(op.f("uq_owned_cards_id_workspace_id"), "owned_cards", type_="unique")
