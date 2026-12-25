"""alerts for administrators about backups that stopped"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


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
    _limit("'price', 'graded', 'gain', 'advice', 'source', 'server'", "'source', 'server'")


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind = 'server'")
    _limit("'price', 'graded', 'gain', 'advice', 'source'", "'source'")
