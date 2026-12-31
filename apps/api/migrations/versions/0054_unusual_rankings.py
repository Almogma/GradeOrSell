"""whether a ranking changed more than any did before, and alerts about the data"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None


KINDS = "'price', 'graded', 'gain', 'advice', 'source', 'server', 'target', 'buy', 'watch'"
WITHOUT_CARD = "'source', 'server', 'buy', 'watch'"


def _limit(kinds: str, without_card: str) -> None:
    for name in ("ck_alerts_kind", "ck_alerts_has_subject"):
        op.drop_constraint(op.f(name), "alerts", type_="check")
    op.create_check_constraint(op.f("ck_alerts_kind"), "alerts", f"kind IN ({kinds})")
    op.create_check_constraint(
        op.f("ck_alerts_has_subject"),
        "alerts",
        f"(kind IN ({without_card})) = (owned_card_id IS NULL)",
    )


def upgrade() -> None:
    _limit(f"{KINDS}, 'health'", f"{WITHOUT_CARD}, 'health'")
    op.add_column("market_rankings", sa.Column("high", postgresql.JSONB(), nullable=True))
    op.add_column("market_rankings", sa.Column("kept", sa.Numeric(5, 4), nullable=True))
    op.add_column("market_rankings", sa.Column("compared_on", sa.Date(), nullable=True))
    op.add_column(
        "market_rankings",
        sa.Column("is_unusual", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind = 'health'")
    _limit(KINDS, WITHOUT_CARD)
    for column in ("is_unusual", "compared_on", "kept", "high"):
        op.drop_column("market_rankings", column)
