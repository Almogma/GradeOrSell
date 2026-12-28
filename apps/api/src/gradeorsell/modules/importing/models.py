from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7


class ImportJob(Base):
    __tablename__ = "import_jobs"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'committed', 'undone')", name="status"),
        UniqueConstraint("id", "workspace_id"),
        Index(None, "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    checksum: Mapped[str] = mapped_column(String(64))
    columns: Mapped[list[str]] = mapped_column(JSONB)
    plan: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(12), default="draft")
    report: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    committed_at: Mapped[datetime | None]


class ImportRow(Base):
    """A line of the file exactly as it was read, and what became of it."""

    __tablename__ = "import_rows"
    __table_args__ = (
        within_workspace("job_id", "import_jobs", ondelete="CASCADE"),
        UniqueConstraint("id", "workspace_id"),
        Index(None, "job_id", "position", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    job_id: Mapped[UUID]
    position: Mapped[int]
    cells: Mapped[list[str]] = mapped_column(JSONB)
    outcome: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class SaleImport(Base):
    """A file with completed sales that was recorded. Undoing removes it with its sales."""

    __tablename__ = "sale_imports"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        Index(None, "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    checksum: Mapped[str] = mapped_column(String(64))
    added: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
