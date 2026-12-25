from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, Index, String, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class Plan(Base):
    """What an account may use. Null means without a limit."""

    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint(
            "most_copies >= 0 AND most_photo_megabytes >= 0 AND questions_per_day >= 0",
            name="not_negative",
        ),
        Index("uq_plans_name_lower", text("lower(name)"), unique=True),
        Index("uq_plans_default", "is_default", unique=True, postgresql_where="is_default"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    name: Mapped[str] = mapped_column(String(60))
    is_default: Mapped[bool] = mapped_column(default=False)
    most_copies: Mapped[int | None]
    most_photo_megabytes: Mapped[int | None]
    questions_per_day: Mapped[int | None]
    # What is off, not what is on, so that a feature of a later release is not off by surprise.
    without: Mapped[list[str]] = mapped_column(ARRAY(String(20)), default=list)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
