"""how often the grading company gave the top grades to a printing"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sale_links", sa.Column("graded", postgresql.JSONB()))


def downgrade() -> None:
    op.drop_column("sale_links", "graded")
