from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Amount, Currency, Result
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.api import CardIds, CardOut, with_estimates
from gradeorsell.modules.selling import service
from gradeorsell.modules.selling.results import Missing

router = APIRouter(prefix="/sold", tags=["sold cards"])


class NewDisposal(BaseModel):
    """Copies of the user that were sold together. The amounts are for each copy."""

    ids: CardIds
    sold_on: date
    price: Amount
    fees: Amount = Decimal(0)
    """What the seller paid of marketplace, payment and shipping."""
    currency: Currency
    sold_to: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""

    @model_validator(mode="after")
    def check(self) -> Self:
        # One day of slack, because the user can be ahead of UTC.
        if self.sold_on > utcnow().date() + timedelta(days=1):
            raise ValueError("the sale is in the future")
        return self

    def terms(self) -> service.Terms:
        return service.Terms(self.sold_on, self.price, self.fees, self.currency, self.sold_to)


class ResultOut(BaseModel):
    """In the user's currency, each amount at the rate of its own day."""

    model_config = ConfigDict(from_attributes=True)

    proceeds: Result | None
    cost: Result | None
    profit: Result | None
    missing: list[Missing]


class SoldOut(BaseModel):
    card: CardOut
    sold_on: date
    price: Amount
    fees: Amount
    currency: Currency
    sold_to: str
    result: ResultOut


class SoldPage(BaseModel):
    items: list[SoldOut]
    currency: Currency
    copies: int
    proceeds: Result | None
    """None when an amount could not be converted."""
    profit: Result | None
    """Of the copies whose costs are all known."""
    counted: int
    """How many copies those are."""


def _out(db: Session, actor: Actor, found: list[service.Sold]) -> list[SoldOut]:
    cards = with_estimates(db, actor, [item.copy for item in found])
    return [
        SoldOut.model_validate(
            {"card": card, "result": item.result}
            | {
                name: getattr(item.disposal, name)
                for name in ("sold_on", "price", "fees", "currency", "sold_to")
            }
        )
        for card, item in zip(cards, found, strict=True)
    ]


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
def sell_cards(body: NewDisposal, actor: CurrentActor, db: Db) -> None:
    """All of them, or none. They leave the collection and stay in its history."""
    service.sell(db, actor, body.ids, body.terms())


@router.get("")
def list_sold(
    actor: CurrentActor,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SoldPage:
    currency = actor.user.preferences.currency
    found, totals = service.history(db, actor, currency, limit=limit, offset=offset)
    return SoldPage(items=_out(db, actor, found), currency=currency, **vars(totals))


@router.get("/{card_id}")
def get_sold(card_id: UUID, actor: CurrentActor, db: Db) -> SoldOut:
    found = service.get(db, actor, card_id, actor.user.preferences.currency)
    return _out(db, actor, [found])[0]


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def take_back(card_id: UUID, actor: CurrentActor, db: Db) -> None:
    """The copy is in the collection again."""
    service.take_back(db, actor, card_id)
