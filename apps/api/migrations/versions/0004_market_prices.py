"""market prices"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0002"
branch_labels = None
depends_on = None

CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "price_products",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("external_id", sa.String(length=80), nullable=False),
        sa.Column("game_slug", sa.String(length=40), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("set_code", sa.String(), nullable=False),
        sa.Column("set_name", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("number", sa.String(), nullable=False),
        sa.Column("number_key", sa.String(), nullable=False),
        sa.Column("rarity", sa.String(), nullable=False),
        sa.Column("finish", sa.String(), nullable=False),
        sa.Column("url", sa.String(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("low", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_slug"], ["games.slug"], name=op.f("fk_price_products_game_slug_games")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_price_products")),
    )
    op.create_index(
        op.f("ix_price_products_game_slug_number_key"),
        "price_products",
        ["game_slug", "number_key"],
        unique=False,
    )
    op.create_index(
        "uq_price_products_external", "price_products", ["provider", "external_id"], unique=True
    )
    op.create_table(
        "price_snapshots",
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("amount", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_price_snapshots_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("product_id", "observed_at", name=op.f("pk_price_snapshots")),
    )
    op.create_table(
        "price_matches",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=True),
        sa.Column("is_manual", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(product_id IS NOT NULL) = (status IN ('automatic', 'confirmed'))",
            name=op.f("ck_price_matches_matched_has_product"),
        ),
        sa.CheckConstraint(
            "status IN ('automatic', 'review', 'confirmed', 'none')",
            name=op.f("ck_price_matches_status"),
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["price_products.id"],
            name=op.f("fk_price_matches_product_id_price_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_price_matches_variant_id_card_variants"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_price_matches_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "workspace_id", "variant_id", "provider", name=op.f("pk_price_matches")
        ),
    )
    op.create_index(
        op.f("ix_price_matches_product_id"), "price_matches", ["product_id"], unique=False
    )
    op.execute("ALTER TABLE price_matches ENABLE ROW LEVEL SECURITY")
    op.execute(
        "CREATE POLICY workspace_isolation ON price_matches "
        f"USING (workspace_id = {CURRENT_WORKSPACE})"
    )

    # Like refresh_card_statistics in 0002: a sync adds many rows at once.
    op.execute(
        """
        CREATE FUNCTION refresh_price_statistics() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS
        'ANALYZE price_products, price_matches'
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION refresh_price_statistics() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION refresh_price_statistics() TO gradeorsell_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION refresh_price_statistics()")
    op.drop_index(op.f("ix_price_matches_product_id"), table_name="price_matches")
    op.drop_table("price_matches")
    op.drop_table("price_snapshots")
    op.drop_index("uq_price_products_external", table_name="price_products")
    op.drop_index(op.f("ix_price_products_game_slug_number_key"), table_name="price_products")
    op.drop_table("price_products")
