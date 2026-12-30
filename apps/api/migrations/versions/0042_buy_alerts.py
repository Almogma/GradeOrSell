"""alerts about cards to buy, which are in no collection"""

from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

KINDS = "'price', 'graded', 'gain', 'advice', 'source', 'server', 'target'"
WITHOUT_CARD = "'source', 'server'"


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
    _limit(f"{KINDS}, 'buy'", f"{WITHOUT_CARD}, 'buy'")


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind = 'buy'")
    _limit(KINDS, WITHOUT_CARD)
