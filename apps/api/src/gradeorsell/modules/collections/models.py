from datetime import datetime
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base
from gradeorsell.core.ids import uuid7


class Collection(Base):
    __tablename__ = "collections"
    __table_args__ = (
        Index("uq_collections_workspace_name", "workspace_id", text("lower(name)"), unique=True),
        # The target for composite foreign keys that keep private rows in one workspace.
        UniqueConstraint("id", "workspace_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
