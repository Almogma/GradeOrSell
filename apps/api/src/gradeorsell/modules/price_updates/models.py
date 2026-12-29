from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.db import Base


class UpdatePlan(Base):
    """How often prices are asked for. One row for the installation. Without it, the default."""

    __tablename__ = "price_update_plan"
    __table_args__ = (
        CheckConstraint("id = 1", name="one_row"),
        CheckConstraint("every_hours IN (1, 3, 6, 12, 24)", name="every_hours"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    every_hours: Mapped[int]
