"""mark alerts about a first verdict as read, because they are no longer made"""

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE alerts SET read_at = now() WHERE read_at IS NULL AND kind = 'advice' "
        "AND details ->> 'before' = 'insufficient_data'"
    )


def downgrade() -> None:
    """They stay read."""
