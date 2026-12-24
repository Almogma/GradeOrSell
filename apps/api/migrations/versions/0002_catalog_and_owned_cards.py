"""catalog and owned cards"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Without a workspace set, the comparison is with NULL and no private row is visible.
CURRENT_WORKSPACE = "nullif(current_setting('app.workspace_id', true), '')::uuid"

HOLO = ["Normal", "Foil"]


def _game(slug: str, name: str, **options: list[str]) -> dict[str, object]:
    empty: dict[str, list[str]] = {
        "rarities": [],
        "editions": [],
        "finishes": [],
        "artworks": [],
    }
    return {"slug": slug, "name": name, "options": empty | options}


# Suggestions for the entry form, not a complete list. Any other value can be typed.
GAMES = [
    _game(
        "one-piece",
        "One Piece Card Game",
        rarities=["C", "UC", "R", "SR", "SEC", "L", "SP", "TR", "P", "DON!!"],
        finishes=HOLO,
        artworks=["Alternate Art", "Parallel", "Manga", "SP", "Wanted Poster", "Full Art"],
    ),
    _game(
        "pokemon",
        "Pokémon",
        rarities=[
            "Common",
            "Uncommon",
            "Rare",
            "Double Rare",
            "Ultra Rare",
            "Illustration Rare",
            "Special Illustration Rare",
            "Hyper Rare",
            "Secret Rare",
            "Promo",
        ],
        editions=["1st Edition", "Unlimited", "Shadowless"],
        finishes=["Normal", "Holofoil", "Reverse Holofoil"],
        artworks=["Full Art", "Alternate Art"],
    ),
    # Four unrelated games, each with its own sets and numbers.
    _game("naruto-kayou", "Naruto (Kayou)", rarities=["R", "SR", "SSR", "TR", "HR", "UR", "SP"]),
    _game("naruto-ccg", "Naruto CCG (Bandai)", editions=["1st Edition", "Unlimited"]),
    _game("naruto-card-game", "Naruto Card Game (Bandai, 2027)"),
    _game("naruto-mythos", "Naruto Mythos"),
    _game("dragon-ball-super", "Dragon Ball Super Card Game", finishes=HOLO),
    _game("dragon-ball-fusion-world", "Dragon Ball Super: Fusion World", finishes=HOLO),
    _game("yugioh", "Yu-Gi-Oh!", editions=["1st Edition", "Unlimited", "Limited Edition"]),
    _game("magic", "Magic: The Gathering", finishes=["Normal", "Foil", "Etched Foil"]),
    _game("lorcana", "Disney Lorcana", finishes=["Normal", "Cold Foil"]),
]


def upgrade() -> None:
    op.create_unique_constraint(
        op.f("uq_collections_id_workspace_id"), "collections", ["id", "workspace_id"]
    )
    games = op.create_table(
        "games",
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("slug", name=op.f("pk_games")),
        sa.UniqueConstraint("name", name=op.f("uq_games_name")),
    )
    op.create_table(
        "card_sets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("game_slug", sa.String(length=40), nullable=False),
        sa.Column("identity_key", sa.String(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["game_slug"], ["games.slug"], name=op.f("fk_card_sets_game_slug_games")
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_sets_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_sets")),
    )
    op.create_index(op.f("ix_card_sets_workspace_id"), "card_sets", ["workspace_id"], unique=False)
    op.create_index(
        "uq_card_sets_identity",
        "card_sets",
        ["game_slug", "identity_key", "workspace_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "import_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("columns", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("plan", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('draft', 'committed', 'undone')", name=op.f("ck_import_jobs_status")
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_import_jobs_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_import_jobs")),
    )
    op.create_index(
        op.f("ix_import_jobs_workspace_id_created_at"),
        "import_jobs",
        ["workspace_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "card_definitions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("set_id", sa.Uuid(), nullable=False),
        sa.Column("identity_key", sa.String(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column("number", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('card', 'sealed')", name=op.f("ck_card_definitions_kind")),
        sa.ForeignKeyConstraint(
            ["set_id"], ["card_sets.id"], name=op.f("fk_card_definitions_set_id_card_sets")
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_definitions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_definitions")),
    )
    op.create_index(
        op.f("ix_card_definitions_workspace_id"), "card_definitions", ["workspace_id"], unique=False
    )
    op.create_index(
        "uq_card_definitions_identity",
        "card_definitions",
        ["set_id", "identity_key", "workspace_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "import_rows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("cells", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("outcome", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["import_jobs.id"],
            name=op.f("fk_import_rows_job_id_import_jobs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_import_rows_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_import_rows")),
    )
    op.create_index(
        op.f("ix_import_rows_job_id_position"), "import_rows", ["job_id", "position"], unique=True
    )
    op.create_table(
        "card_variants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=True),
        sa.Column("definition_id", sa.Uuid(), nullable=False),
        sa.Column("identity_key", sa.String(), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("rarity", sa.String(length=60), nullable=False),
        sa.Column("edition", sa.String(length=60), nullable=False),
        sa.Column("finish", sa.String(length=60), nullable=False),
        sa.Column("artwork", sa.String(length=60), nullable=False),
        sa.Column("detail", sa.String(length=120), nullable=False),
        sa.Column("is_promo", sa.Boolean(), nullable=False),
        sa.Column("is_reprint", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["definition_id"],
            ["card_definitions.id"],
            name=op.f("fk_card_variants_definition_id_card_definitions"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_variants_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_variants")),
    )
    op.create_index(
        op.f("ix_card_variants_workspace_id"), "card_variants", ["workspace_id"], unique=False
    )
    op.create_index(
        "uq_card_variants_identity",
        "card_variants",
        ["definition_id", "identity_key", "workspace_id"],
        unique=True,
        postgresql_nulls_not_distinct=True,
    )
    op.create_table(
        "owned_cards",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("collection_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("condition", sa.String(length=20), nullable=True),
        sa.Column("grading_company", sa.String(length=20), nullable=True),
        sa.Column("grade", sa.Numeric(precision=3, scale=1), nullable=True),
        sa.Column("grade_label", sa.String(length=40), nullable=False),
        sa.Column("certification_number", sa.String(length=40), nullable=False),
        sa.Column("notes", sa.String(length=4000), nullable=False),
        sa.Column("import_row_id", sa.Uuid(), nullable=True),
        sa.Column("import_key", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "CASE WHEN grading_company IS NULL "
            "THEN grade IS NULL AND grade_label = '' AND certification_number = '' "
            "ELSE condition IS NULL AND (grade IS NOT NULL OR grade_label <> '') END",
            name=op.f("ck_owned_cards_raw_or_graded"),
        ),
        sa.CheckConstraint(
            "condition IN ("
            "'near_mint', 'lightly_played', 'moderately_played', 'heavily_played', 'damaged')",
            name=op.f("ck_owned_cards_condition"),
        ),
        sa.CheckConstraint(
            "grade BETWEEN 1 AND 10 AND grade * 2 = trunc(grade * 2)",
            name=op.f("ck_owned_cards_grade"),
        ),
        sa.ForeignKeyConstraint(
            ["collection_id", "workspace_id"],
            ["collections.id", "collections.workspace_id"],
            name="fk_owned_cards_collection",
        ),
        sa.ForeignKeyConstraint(
            ["import_row_id"],
            ["import_rows.id"],
            name=op.f("fk_owned_cards_import_row_id_import_rows"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["card_variants.id"],
            name=op.f("fk_owned_cards_variant_id_card_variants"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_owned_cards_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_owned_cards")),
    )
    op.create_index(
        op.f("ix_owned_cards_collection_id"), "owned_cards", ["collection_id"], unique=False
    )
    op.create_index(
        op.f("ix_owned_cards_import_row_id"), "owned_cards", ["import_row_id"], unique=False
    )
    op.create_index(op.f("ix_owned_cards_variant_id"), "owned_cards", ["variant_id"], unique=False)
    op.create_index(
        op.f("ix_owned_cards_workspace_id_created_at"),
        "owned_cards",
        ["workspace_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "uq_owned_cards_certification",
        "owned_cards",
        ["workspace_id", "grading_company", "certification_number"],
        unique=True,
        postgresql_where=sa.text("certification_number <> ''"),
    )
    op.create_table(
        "card_acquisitions",
        sa.Column("owned_card_id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("acquired_on", sa.Date(), nullable=True),
        sa.Column("price", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("expenses", sa.Numeric(precision=19, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("source", sa.String(length=160), nullable=False),
        sa.CheckConstraint(
            "currency IS NOT NULL OR (price IS NULL AND expenses IS NULL)",
            name=op.f("ck_card_acquisitions_has_currency"),
        ),
        sa.CheckConstraint(
            "price >= 0 AND expenses >= 0", name=op.f("ck_card_acquisitions_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["owned_card_id"],
            ["owned_cards.id"],
            name=op.f("fk_card_acquisitions_owned_card_id_owned_cards"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_card_acquisitions_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("owned_card_id", name=op.f("pk_card_acquisitions")),
    )

    op.bulk_insert(games, [{**game, "position": n} for n, game in enumerate(GAMES)])
    op.execute("REVOKE INSERT, UPDATE, DELETE ON games FROM gradeorsell_app")

    for table in ("owned_cards", "card_acquisitions", "import_jobs", "import_rows"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )

    # Shared entries can be read by everyone and changed by nobody. See ADR 0009.
    for table in ("card_sets", "card_definitions", "card_variants"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY shared_read ON {table} FOR SELECT USING (workspace_id IS NULL)")
        op.execute(
            f"CREATE POLICY workspace_isolation ON {table} "
            f"USING (workspace_id = {CURRENT_WORKSPACE})"
        )

    # After a large import the planner still believes that the tables are almost empty and
    # picks plans that take seconds. Only a table's owner may refresh its statistics.
    op.execute(
        """
        CREATE FUNCTION refresh_card_statistics() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS
        'ANALYZE card_sets, card_definitions, card_variants, owned_cards, card_acquisitions'
        """
    )
    op.execute("REVOKE EXECUTE ON FUNCTION refresh_card_statistics() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION refresh_card_statistics() TO gradeorsell_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION refresh_card_statistics()")
    op.drop_table("card_acquisitions")
    op.drop_index(
        "uq_owned_cards_certification",
        table_name="owned_cards",
        postgresql_where=sa.text("certification_number <> ''"),
    )
    op.drop_index(op.f("ix_owned_cards_workspace_id_created_at"), table_name="owned_cards")
    op.drop_index(op.f("ix_owned_cards_variant_id"), table_name="owned_cards")
    op.drop_index(op.f("ix_owned_cards_import_row_id"), table_name="owned_cards")
    op.drop_index(op.f("ix_owned_cards_collection_id"), table_name="owned_cards")
    op.drop_table("owned_cards")
    op.drop_index(
        "uq_card_variants_identity", table_name="card_variants", postgresql_nulls_not_distinct=True
    )
    op.drop_index(op.f("ix_card_variants_workspace_id"), table_name="card_variants")
    op.drop_table("card_variants")
    op.drop_index(op.f("ix_import_rows_job_id_position"), table_name="import_rows")
    op.drop_table("import_rows")
    op.drop_index(
        "uq_card_definitions_identity",
        table_name="card_definitions",
        postgresql_nulls_not_distinct=True,
    )
    op.drop_index(op.f("ix_card_definitions_workspace_id"), table_name="card_definitions")
    op.drop_table("card_definitions")
    op.drop_index(op.f("ix_import_jobs_workspace_id_created_at"), table_name="import_jobs")
    op.drop_table("import_jobs")
    op.drop_index(
        "uq_card_sets_identity", table_name="card_sets", postgresql_nulls_not_distinct=True
    )
    op.drop_index(op.f("ix_card_sets_workspace_id"), table_name="card_sets")
    op.drop_table("card_sets")
    op.drop_table("games")
    op.drop_constraint(op.f("uq_collections_id_workspace_id"), "collections", type_="unique")
