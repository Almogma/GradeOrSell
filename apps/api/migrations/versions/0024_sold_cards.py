"""sold cards"""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"
UNIQUE = "uq_owned_cards_certification"
CERTIFIED = ["workspace_id", "grading_company", "certification_number"]


def upgrade() -> None:
    op.add_column("owned_cards", sa.Column("sold_on", sa.Date()))
    op.drop_index(UNIQUE, "owned_cards")
    op.create_index(
        UNIQUE,
        "owned_cards",
        CERTIFIED,
        unique=True,
        postgresql_where=sa.text("certification_number <> '' AND sold_on IS NULL"),
    )
    op.create_table(
        "card_disposals",
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("sold_on", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("fees", sa.Numeric(precision=19, scale=4), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("sold_to", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("price >= 0 AND fees >= 0", name=op.f("ck_card_disposals_not_negative")),
        sa.ForeignKeyConstraint(
            ["owned_card_id", "workspace_id"],
            ["owned_cards.id", "owned_cards.workspace_id"],
            name=op.f("fk_card_disposals_owned_card_id_workspace_id_owned_cards"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_disposals_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("owned_card_id", name=op.f("pk_card_disposals")),
    )
    op.create_index(
        op.f("ix_card_disposals_workspace_id_sold_on"),
        "card_disposals",
        ["workspace_id", "sold_on"],
    )
    op.execute("ALTER TABLE card_disposals ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON card_disposals "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )


def downgrade() -> None:
    # Without the column nothing says that a copy is gone, so the sold ones go too.
    op.execute("DELETE FROM owned_cards WHERE sold_on IS NOT NULL")
    op.drop_table("card_disposals")
    op.drop_index(UNIQUE, "owned_cards")
    op.drop_column("owned_cards", "sold_on")
    op.create_index(
        UNIQUE,
        "owned_cards",
        CERTIFIED,
        unique=True,
        postgresql_where=sa.text("certification_number <> ''"),
    )
