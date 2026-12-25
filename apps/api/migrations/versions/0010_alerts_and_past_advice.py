"""alerts and past advice"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "alert_preferences",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("inputs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_alert_preferences_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("workspace_id", name=op.f("pk_alert_preferences")),
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=True),
        sa.Column("variant_id", sa.Uuid(), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(kind = 'source') = (owned_card_id IS NULL)", name=op.f("ck_alerts_has_subject")
        ),
        sa.CheckConstraint("kind IN ('price', 'advice', 'source')", name=op.f("ck_alerts_kind")),
        sa.ForeignKeyConstraint(
            ["owned_card_id"],
            ["owned_cards.id"],
            name=op.f("fk_alerts_owned_card_id_owned_cards"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_alerts_variant_id_card_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_alerts_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alerts")),
    )
    op.create_index(op.f("ix_alerts_owned_card_id"), "alerts", ["owned_card_id"], unique=False)
    op.create_index(
        "ix_alerts_unread",
        "alerts",
        ["workspace_id"],
        unique=False,
        postgresql_where="read_at IS NULL",
    )
    op.create_index(op.f("ix_alerts_variant_id"), "alerts", ["variant_id"], unique=False)
    op.create_index(
        op.f("ix_alerts_workspace_id_created_at"),
        "alerts",
        ["workspace_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "recommendations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("owned_card_id", sa.Uuid(), nullable=True),
        sa.Column("method", sa.String(length=8), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("scenario", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("facts", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owned_card_id"],
            ["owned_cards.id"],
            name=op.f("fk_recommendations_owned_card_id_owned_cards"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_recommendations_variant_id_card_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_recommendations_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendations")),
    )
    op.create_index(
        op.f("ix_recommendations_owned_card_id"), "recommendations", ["owned_card_id"], unique=False
    )
    op.create_index(
        op.f("ix_recommendations_workspace_id_variant_id_created_at"),
        "recommendations",
        ["workspace_id", "variant_id", "created_at"],
        unique=False,
    )

    for table in ("alerts", "alert_preferences", "recommendations"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_recommendations_workspace_id_variant_id_created_at"), table_name="recommendations"
    )
    op.drop_index(op.f("ix_recommendations_owned_card_id"), table_name="recommendations")
    op.drop_table("recommendations")
    op.drop_index(op.f("ix_alerts_workspace_id_created_at"), table_name="alerts")
    op.drop_index(op.f("ix_alerts_variant_id"), table_name="alerts")
    op.drop_index("ix_alerts_unread", table_name="alerts", postgresql_where="read_at IS NULL")
    op.drop_index(op.f("ix_alerts_owned_card_id"), table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("alert_preferences")
