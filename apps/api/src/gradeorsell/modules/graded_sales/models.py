"""What a source of graded sales calls our printings and sets."""

from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, String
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
    # How many copies PSA has graded, and how many of them are a 10 or a 9. Null: not asked yet.
    # Empty: the source does not know.
    graded: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    # Null: the entry is known, and its sales were not asked for yet.
    checked_at: Mapped[datetime | None]


class SaleChoice(Base):
    """What a person chose at one source. The link follows it whenever that source is in use."""

    __tablename__ = "sale_choices"

    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True
    )
    variant_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_variants.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(20), primary_key=True)
    # Null: none of its entries is this printing.
    entry: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))


class PopulationDay(Base):
    """What `graded` of a link was on a day. It starts with the first answer about a printing."""

    __tablename__ = "population_days"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "variant_id"],
            ["sale_links.workspace_id", "sale_links.variant_id"],
            ondelete="CASCADE",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(primary_key=True)
    variant_id: Mapped[UUID] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    graded: Mapped[dict[str, Any]] = mapped_column(JSONB)


class SetList(Base):
    """Every version of the cards of one set that the grading company has registered.

    It is the source's catalog and says nothing about anybody's collection, so all workspaces
    share it. It is read and replaced as a whole.
    """

    __tablename__ = "graded_set_lists"

    card_set_id: Mapped[UUID] = mapped_column(
        ForeignKey("card_sets.id", ondelete="CASCADE"), primary_key=True
    )
    language: Mapped[str] = mapped_column(String(8), primary_key=True)
    provider: Mapped[str] = mapped_column(String(20))
    # Null: the source has no set with this name. Then its cards are searched one by one.
    external_key: Mapped[str | None] = mapped_column(String(200))
    entries: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    read_at: Mapped[datetime]
