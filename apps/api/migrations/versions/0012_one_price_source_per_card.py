"""one price source per card"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("pk_price_matches", "price_matches", type_="primary")
    # Until now there was one source, so nothing is a duplicate. This makes sure of it.
    op.execute(
        """
        DELETE FROM price_matches AS older USING price_matches AS newer
        WHERE older.workspace_id = newer.workspace_id AND older.variant_id = newer.variant_id
          AND (older.is_manual, older.updated_at, older.provider)
            < (newer.is_manual, newer.updated_at, newer.provider)
        """
    )
    op.create_primary_key("pk_price_matches", "price_matches", ["workspace_id", "variant_id"])


def downgrade() -> None:
    op.drop_constraint("pk_price_matches", "price_matches", type_="primary")
    op.create_primary_key(
        "pk_price_matches", "price_matches", ["workspace_id", "variant_id", "provider"]
    )
