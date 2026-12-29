"""mark medians that hold the first and the corrected print of a card

A source that knows a card by its product at TCGplayer counts both together, although one can
bring several times as much as the other. The next collecting of graded sales sets the marks.
"""

import sqlalchemy as sa
from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "graded_medians",
        sa.Column("mixes_prints", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("graded_medians", "mixes_prints")
