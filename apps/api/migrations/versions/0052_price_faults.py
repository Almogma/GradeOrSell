"""why a price cannot be relied on"""

import sqlalchemy as sa
from alembic import op

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("price_products", sa.Column("fault", sa.String(length=12)))


def downgrade() -> None:
    op.drop_column("price_products", "fault")
