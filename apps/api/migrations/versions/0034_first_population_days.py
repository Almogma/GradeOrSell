"""counts of graded copies that were read before the days were kept

They stand on the link only, so the page of a card said that they were never read.
"""

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "INSERT INTO population_days (workspace_id, variant_id, day, graded) "
        "SELECT workspace_id, variant_id, (checked_at AT TIME ZONE 'UTC')::date, graded "
        "FROM sale_links "
        "WHERE entry IS NOT NULL AND checked_at IS NOT NULL AND graded ? 'total' "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    """The days look like all others, and are just as true."""
