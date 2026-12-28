"""Photos of physical cards, and what was measured and seen on them."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, within_workspace
from gradeorsell.core.ids import uuid7

SIDES = "side IN ('front', 'back')"


def _owned_card(table: str) -> ForeignKeyConstraint:
    # Both columns, so that a photo can never belong to another workspace's card.
    return ForeignKeyConstraint(
        ["owned_card_id", "workspace_id"],
        ["owned_cards.id", "owned_cards.workspace_id"],
        name=f"fk_{table}_owned_card",
        ondelete="CASCADE",
    )


def _observation(column: str) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ('clean', 'minor', 'major')", name=column)


class CardImage(Base):
    __tablename__ = "card_images"
    __table_args__ = (
        _owned_card("card_images"),
        CheckConstraint(SIDES, name="side"),
        UniqueConstraint("id", "workspace_id"),
        Index(None, "owned_card_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    owned_card_id: Mapped[UUID]
    side: Mapped[str] = mapped_column(String(5))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int]
    width: Mapped[int]
    height: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ConditionAssessment(Base):
    """One examination of one copy. A new one is added; an old one is never changed."""

    __tablename__ = "condition_assessments"
    __table_args__ = (
        _owned_card("condition_assessments"),
        _observation("corners"),
        _observation("edges"),
        _observation("surface"),
        UniqueConstraint("id", "workspace_id"),
        Index(None, "owned_card_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid7)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    owned_card_id: Mapped[UUID]
    # The way the numbers were obtained. Results of different methods are not comparable.
    method: Mapped[str] = mapped_column(String(40))
    # What the owner saw on the card itself. Null means "not checked".
    corners: Mapped[str | None] = mapped_column(String(10))
    edges: Mapped[str | None] = mapped_column(String(10))
    surface: Mapped[str | None] = mapped_column(String(10))
    notes: Mapped[str] = mapped_column(String(2000), default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    sides: Mapped[list["AssessedSide"]] = relationship(
        cascade="all, delete-orphan", order_by="AssessedSide.side.desc()"
    )


class AssessedSide(Base):
    """Measurements of one side. Null borders mean that the card has none to measure."""

    __tablename__ = "assessed_sides"
    __table_args__ = (
        within_workspace("assessment_id", "condition_assessments", ondelete="CASCADE"),
        within_workspace("image_id", "card_images", ondelete="SET NULL (image_id)"),
        CheckConstraint(SIDES, name="side"),
        CheckConstraint(
            "num_nonnulls(border_top, border_right, border_bottom, border_left) IN (0, 4)",
            name="all_borders_or_none",
        ),
        Index(None, "image_id"),
    )

    assessment_id: Mapped[UUID] = mapped_column(primary_key=True)
    side: Mapped[str] = mapped_column(String(5), primary_key=True)
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    # The measurements outlive a photo that the owner deletes.
    image_id: Mapped[UUID | None]
    card_format: Mapped[str] = mapped_column(String(20))
    border_top: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    border_right: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    border_bottom: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    border_left: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    # Everything else needed to repeat or question the measurement.
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB)
