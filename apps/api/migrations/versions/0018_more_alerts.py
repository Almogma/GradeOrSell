"""alerts for graded values and for a higher expected gain"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

NAME = "ck_alerts_kind"


def upgrade() -> None:
    op.drop_constraint(op.f(NAME), "alerts", type_="check")
    op.create_check_constraint(
        op.f(NAME), "alerts", "kind IN ('price', 'graded', 'gain', 'advice', 'source')"
    )


def downgrade() -> None:
    op.execute("DELETE FROM alerts WHERE kind IN ('graded', 'gain')")
    op.drop_constraint(op.f(NAME), "alerts", type_="check")
    op.create_check_constraint(op.f(NAME), "alerts", "kind IN ('price', 'advice', 'source')")
