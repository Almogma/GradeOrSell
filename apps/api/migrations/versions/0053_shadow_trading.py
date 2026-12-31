"""portfolios of cards that nobody bought"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

# Those that others point at come first.
TABLES = (
    "shadow_rounds",
    "shadow_candidates",
    "shadow_portfolios",
    "shadow_looks",
    "shadow_marks",
    "shadow_results",
)


def _of_round(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["made_on"],
        ["shadow_rounds.made_on"],
        name=op.f(f"fk_{table}_made_on_shadow_rounds"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "shadow_rounds",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("versions", postgresql.JSONB(), nullable=False),
        sa.Column("costs", postgresql.JSONB(), nullable=False),
        sa.Column("considered", sa.Integer(), nullable=False),
        sa.Column("closed", postgresql.JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("made_on", name=op.f("pk_shadow_rounds")),
    )
    op.create_table(
        "shadow_candidates",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("facts", postgresql.JSONB(), nullable=False),
        _of_round("shadow_candidates"),
        sa.PrimaryKeyConstraint("made_on", "product_id", name=op.f("pk_shadow_candidates")),
    )
    op.create_table(
        "shadow_portfolios",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("strategy", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("budget", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_replay", sa.Boolean(), nullable=False),
        sa.Column("cards", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        _of_round("shadow_portfolios"),
        sa.PrimaryKeyConstraint(
            "made_on", "strategy", "version", "budget", name=op.f("pk_shadow_portfolios")
        ),
    )
    op.create_table(
        "shadow_looks",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("looked_on", sa.Date(), nullable=False),
        _of_round("shadow_looks"),
        sa.PrimaryKeyConstraint("made_on", "days", name=op.f("pk_shadow_looks")),
    )
    op.create_table(
        "shadow_marks",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("price", sa.Numeric(precision=19, scale=4)),
        sa.Column("pay", sa.Numeric(precision=19, scale=4)),
        sa.Column("graded", sa.Numeric(precision=19, scale=4)),
        sa.ForeignKeyConstraint(
            ["made_on", "days"],
            ["shadow_looks.made_on", "shadow_looks.days"],
            name=op.f("fk_shadow_marks_made_on_shadow_looks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("made_on", "days", "product_id", name=op.f("pk_shadow_marks")),
    )
    key = ["made_on", "strategy", "version", "budget"]
    op.create_table(
        "shadow_results",
        sa.Column("made_on", sa.Date(), nullable=False),
        sa.Column("strategy", sa.String(length=20), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("budget", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("days", sa.Integer(), nullable=False),
        sa.Column("rules", sa.Integer(), nullable=False),
        sa.Column("net", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("marked", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("used", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("fees", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("bought", sa.Integer(), nullable=False),
        sa.Column("missed", sa.Integer(), nullable=False),
        sa.Column("unpriced", sa.Integer(), nullable=False),
        sa.Column("lost", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            key,
            [f"shadow_portfolios.{column}" for column in key],
            name=op.f("fk_shadow_results_made_on_shadow_portfolios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(*key, "days", "rules", name=op.f("pk_shadow_results")),
    )
    for table in TABLES:
        op.execute(
            f"CREATE TRIGGER never_changed BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION refuse_change()"
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_table(table)
