from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Amount, Ratio
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.marketplaces.registry import PROVIDERS
from gradeorsell.modules.pricing import portfolio, service
from gradeorsell.modules.pricing.history import changes
from gradeorsell.modules.pricing.models import PriceProduct

router = APIRouter(prefix="/cards", tags=["prices"])
portfolio_router = APIRouter(prefix="/portfolio", tags=["prices"])

MAX_CANDIDATES = 30


class Product(BaseModel):
    id: UUID
    name: str
    set_name: str
    number: str
    finish: str
    url: str
    amount: Amount | None
    low: Amount | None
    """The lowest asking price. Not a sale and not a value."""
    currency: str | None
    seen_at: datetime

    @classmethod
    def of(cls, product: PriceProduct) -> "Product":
        return cls.model_validate(product, from_attributes=True)


class PricePoint(BaseModel):
    observed_at: datetime
    amount: Amount | None


class PriceChange(BaseModel):
    days: int
    before: Amount
    fraction: Ratio
    """0.1 is 10% more than before."""


class CardPrice(BaseModel):
    source: str | None
    """Null when no price source is turned on."""
    status: Literal["automatic", "review", "confirmed", "none"]
    product: Product | None
    history: list[PricePoint]
    """Each change that we know of. A null amount means that there was no price."""
    changes: list[PriceChange]
    """Periods without a known earlier price are left out."""
    candidates: list[Product]


class PriceChoice(BaseModel):
    product_id: UUID | None
    """Null says that no product is this card."""


def _price(db: Session, actor: Actor, card_id: UUID) -> CardPrice:
    card = inventory.get(db, actor, card_id)
    found = service.details(db, actor, card.variant)
    source = service.current_source()
    return CardPrice(
        source=PROVIDERS[source]().name if source else None,
        status=cast(
            Literal["automatic", "review", "confirmed", "none"],
            found.match.status if found.match else "none",
        ),
        product=Product.of(found.product) if found.product else None,
        history=[
            PricePoint(observed_at=item.observed_at, amount=item.amount) for item in found.history
        ],
        changes=[
            PriceChange.model_validate(item, from_attributes=True)
            for item in changes(
                found.history, found.product.amount if found.product else None, utcnow()
            )
        ],
        candidates=[Product.of(item) for item in found.candidates[:MAX_CANDIDATES]],
    )


@router.get("/{card_id}/price")
def get_price(card_id: UUID, actor: CurrentActor, db: Db) -> CardPrice:
    """The estimate for this printing, its history, and products it could be instead."""
    return _price(db, actor, card_id)


@router.put("/{card_id}/price")
def choose_price(card_id: UUID, body: PriceChoice, actor: CurrentActor, db: Db) -> CardPrice:
    """Decide which product this printing is. Counts for all copies of the printing."""
    card = inventory.get(db, actor, card_id)
    service.choose(db, actor, card.variant, body.product_id)
    return _price(db, actor, card_id)


class Total(BaseModel):
    currency: str
    amount: Amount


class Slice(BaseModel):
    key: str
    name: str
    copies: int
    priced: int
    amount: Amount


class Portfolio(BaseModel):
    source: str | None
    estimates: list[Total]
    """Ungraded cards and sealed products with an estimate. Nothing else is in it."""
    invested: list[Total]
    """What is known to have been paid, in the currencies it was paid in."""
    copies: int
    raw: int
    graded: int
    sealed: int
    priced: int
    review: int
    without_cost: int
    by_game: list[Slice]
    by_collection: list[Slice]


@portfolio_router.get("")
def get_portfolio(
    actor: CurrentActor, db: Db, collection: Annotated[UUID | None, Query()] = None
) -> Portfolio:
    result = portfolio.summarize(db, actor, collection)
    source = service.current_source()

    def slices(items: list[portfolio.Slice]) -> list[Slice]:
        return [Slice.model_validate(item, from_attributes=True) for item in items]

    def totals(amounts: dict[str, Decimal]) -> list[Total]:
        return [Total(currency=currency, amount=amount) for currency, amount in amounts.items()]

    return Portfolio(
        source=PROVIDERS[source]().name if source else None,
        estimates=totals(result.estimates),
        invested=totals(result.invested),
        copies=result.copies,
        raw=result.raw,
        graded=result.graded,
        sealed=result.sealed,
        priced=result.priced,
        review=result.review,
        without_cost=result.without_cost,
        by_game=slices(result.by_game),
        by_collection=slices(result.by_collection),
    )
