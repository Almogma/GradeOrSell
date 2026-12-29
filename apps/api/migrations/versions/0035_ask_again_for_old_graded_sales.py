"""ask again for graded sales that were read from the source's full ledger

The first version read every sale that the source ever recorded, also those that it excludes itself.
Later answers have at most ten sales of a grade and leave these out. The old sales stay until the
new answer replaces them, so no card loses its price in between.
"""

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE sale_links SET checked_at = NULL "
        "FROM (SELECT DISTINCT workspace_id, variant_id FROM sales WHERE provider = 'assetra' "
        "GROUP BY workspace_id, variant_id, grade HAVING count(*) > 10) AS old "
        "WHERE sale_links.workspace_id = old.workspace_id "
        "AND sale_links.variant_id = old.variant_id AND sale_links.entry IS NOT NULL"
    )


def downgrade() -> None:
    """Asking again changes nothing that has to be undone."""
