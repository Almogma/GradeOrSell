"""which print a card is, when a person said so"""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "price_matches",
        sa.Column("is_print_known", sa.Boolean(), server_default="false", nullable=False),
    )
    op.execute(
        "UPDATE price_matches SET is_print_known = true FROM sale_links "
        "WHERE sale_links.workspace_id = price_matches.workspace_id "
        "AND sale_links.variant_id = price_matches.variant_id "
        "AND sale_links.is_manual AND sale_links.entry IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("price_matches", "is_print_known")
