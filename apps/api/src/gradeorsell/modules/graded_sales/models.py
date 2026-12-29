"""Which entry of a source of graded sales a printing is."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gradeorsell.core.db import Base


class SaleLink(Base):
    """The answer for one printing of a workspace. No row: never asked."""

    __tablename__ = "sale_links"
    __table_args__ = (
        CheckConstraint("status IN ('automatic', 'confirmed', 'review', 'none')", name="status"),
        CheckConstraint(
            "(entry IS NOT NULL) = (status IN ('automatic', 'confirmed'))", name="linked_has_entry"
        ),
        CheckConstraint("doubt IN ('', 'price')", name="doubt"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12))
    # Why a person should look, although one entry fits.
    doubt: Mapped[str] = mapped_column(String(12), default="", server_default="")
    entry: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    candidates: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    # A person decided. Collecting keeps to it.
    is_manual: Mapped[bool] = mapped_column(default=False, server_default="false")
    # Null: a person chose the entry, and its sales were not asked for yet.
    checked_at: Mapped[datetime | None]
