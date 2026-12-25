"""plans: limits and feature switches for accounts"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("most_copies", sa.Integer(), nullable=True),
        sa.Column("most_photo_megabytes", sa.Integer(), nullable=True),
        sa.Column("questions_per_day", sa.Integer(), nullable=True),
        sa.Column("without", postgresql.ARRAY(sa.String(length=20)), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "most_copies >= 0 AND most_photo_megabytes >= 0 AND questions_per_day >= 0",
            name=op.f("ck_plans_not_negative"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_plans")),
    )
    op.create_index("uq_plans_name_lower", "plans", [sa.text("lower(name)")], unique=True)
    op.create_index(
        "uq_plans_default",
        "plans",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.execute(
        "INSERT INTO plans (id, name, is_default, without, created_at) "
        "VALUES (gen_random_uuid(), 'Standard', true, '{}', now())"
    )
    op.add_column("users", sa.Column("plan_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        op.f("fk_users_plan_id_plans"), "users", "plans", ["plan_id"], ["id"], ondelete="SET NULL"
    )


def downgrade() -> None:
    op.drop_column("users", "plan_id")
    op.drop_table("plans")
