"""What a daily summary says. It is kept as it was sent."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from gradeorsell.core.money import Currency, Ratio, Result
from gradeorsell.modules.notifications.values import Kind


class PriceMove(BaseModel):
    card_id: UUID
    """One of the copies."""
    copies: int
    before: Result
    amount: Result
    fraction: Ratio
    """In the currency of the source, like every price change."""


class Moves(BaseModel):
    currency: Currency
    change: Result
    """Of all copies together, without the prices that are in doubt."""
    up: list[PriceMove]
    down: list[PriceMove]
    doubtful: list[PriceMove]
    """The largest ones that are in doubt. They count nowhere else."""
    doubtful_count: int


class Pick(BaseModel):
    card_id: UUID
    amount: Result
    """What a sale leaves after the fees, or what the grade brings against selling raw."""
    grade: str | None = None


class Picks(BaseModel):
    currency: Currency
    count: int
    """All printings that are on the list today."""
    new: int | None
    """Those that were on no list of the last days. None when there was none to compare with."""
    items: list[Pick]
    """The best of the new ones, or of all when none is new."""


class Updates(BaseModel):
    """Alerts that only inform. Their page has each of them."""

    kind: Kind
    count: int


class Contents(BaseModel):
    since: datetime
    """What the prices are compared with: the summary before this one, or a day ago."""
    prices_from: datetime | None
    """When the sources last had prices, if that is too long ago. None: they are up to date."""
    moves: Moves
    grading: Picks
    selling: Picks
    updates: list[Updates] = []
    """Since the summary before. Empty in a summary from before they were counted."""

    @property
    def card_ids(self) -> list[UUID]:
        """Of every card that is named."""
        moves = (*self.moves.up, *self.moves.down, *self.moves.doubtful)
        picks = (*self.grading.items, *self.selling.items)
        return list({*(item.card_id for item in moves), *(item.card_id for item in picks)})
