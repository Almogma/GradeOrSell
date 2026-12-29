"""lists of the graded versions of a set, and medians from a source"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "graded_set_lists",
        sa.Column("card_set_id", sa.Uuid(), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("external_key", sa.String(length=200)),
        sa.Column("entries", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["card_set_id"],
            ["card_sets.id"],
            name=op.f("fk_graded_set_lists_card_set_id_card_sets"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("card_set_id", "language", name=op.f("pk_graded_set_lists")),
    )
    op.create_table(
        "graded_medians",
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("product_id", sa.String(length=20), nullable=False),
        sa.Column("grades", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("provider", "product_id", name=op.f("pk_graded_medians")),
    )


def downgrade() -> None:
    op.drop_table("graded_medians")
    op.drop_table("graded_set_lists")
