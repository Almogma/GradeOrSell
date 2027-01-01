from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Currency, Ratio, Result
from gradeorsell.modules.daily_summary import service
from gradeorsell.modules.daily_summary.values import Contents, Picks, PriceMove, Updates
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe

router = APIRouter(prefix="/daily-summary", tags=["alerts"])


class SummaryMove(BaseModel):
    card: CardOut
    copies: int
    before: Result
    amount: Result
    fraction: Ratio


class SummaryMoves(BaseModel):
    currency: Currency
    change: Result
    """Of all copies together, without the prices that are in doubt."""
    up: list[SummaryMove]
    down: list[SummaryMove]
    doubtful: list[SummaryMove]
    doubtful_count: int


class SummaryPick(BaseModel):
    card: CardOut
    amount: Result
    """What a sale leaves after the fees, or what the grade brings against selling raw."""
    grade: str | None


class SummaryPicks(BaseModel):
    currency: Currency
    count: int
    new: int | None
    """Null for the first summary, which has none to compare with."""
    items: list[SummaryPick]
    """The best of the new ones, or of all when none is new."""


class SummaryOut(BaseModel):
    day: date
    created_at: datetime
    since: datetime
    prices_from: datetime | None
    """When the sources last had prices, if that is too long ago."""
    moves: SummaryMoves
    grading: SummaryPicks
    selling: SummaryPicks
    updates: list[Updates]
    """How many alerts there were that only inform."""


@router.get("")
def get_daily_summary(actor: CurrentActor, db: Db) -> SummaryOut | None:
    """The newest one, as it was sent. Cards that were deleted since are left out."""
    found = service.latest(db, actor)
    if found is None:
        return None
    contents = Contents.model_validate(found.contents)
    copies = inventory.get_many(db, actor, contents.card_ids)
    cards = {card.id: card for card in describe(db, actor, copies)}
    moves = contents.moves
    return SummaryOut(
        day=found.day,
        created_at=found.created_at,
        since=contents.since,
        prices_from=contents.prices_from,
        moves=SummaryMoves(
            currency=moves.currency,
            change=moves.change,
            up=_moves(moves.up, cards),
            down=_moves(moves.down, cards),
            doubtful=_moves(moves.doubtful, cards),
            doubtful_count=moves.doubtful_count,
        ),
        grading=_picks(contents.grading, cards),
        selling=_picks(contents.selling, cards),
        updates=contents.updates,
    )


def _moves(moves: list[PriceMove], cards: dict[UUID, CardOut]) -> list[SummaryMove]:
    return [
        SummaryMove(
            card=cards[item.card_id],
            copies=item.copies,
            before=item.before,
            amount=item.amount,
            fraction=item.fraction,
        )
        for item in moves
        if item.card_id in cards
    ]


def _picks(picks: Picks, cards: dict[UUID, CardOut]) -> SummaryPicks:
    return SummaryPicks(
        currency=picks.currency,
        count=picks.count,
        new=picks.new,
        items=[
            SummaryPick(card=cards[item.card_id], amount=item.amount, grade=item.grade)
            for item in picks.items
            if item.card_id in cards
        ],
    )
