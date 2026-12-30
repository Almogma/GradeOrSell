"""keep what a source says that the ungraded card sold for, and what another says of a ten

The first comes in the same answer as the medians of the grades, and tells an estimate that is
far above the sales. Null: not asked since this column exists, so the next round asks again.
The second is an estimate of the source of sales, which tells a median that it does not agree with.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("graded_medians", sa.Column("ungraded", JSONB(none_as_null=True)))
    op.add_column("graded_medians", sa.Column("other_ten", sa.Numeric(19, 4)))


def downgrade() -> None:
    op.drop_column("graded_medians", "other_ten")
    op.drop_column("graded_medians", "ungraded")
