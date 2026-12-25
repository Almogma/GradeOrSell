from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class SavedFilter(Base):
    """A name for the filters and the order of a list, as they stand in its address."""

    __tablename__ = "saved_filters"
    __table_args__ = (
        CheckConstraint("list IN ('cards', 'opportunities')", name="list"),
        Index("uq_saved_filters_name", "workspace_id", "list", text("lower(name)"), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    list: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(60))
    # Read by the page like any address, which ignores what it does not know.
    query: Mapped[str] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
