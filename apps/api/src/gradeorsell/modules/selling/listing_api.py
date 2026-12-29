from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Currency, Result
from gradeorsell.modules.inventory.values import Condition
from gradeorsell.modules.recommendations.api import ReasonOut
from gradeorsell.modules.selling import offers
from gradeorsell.modules.selling.listing import CURRENCY, EBAY_CONDITIONS, Limit

router = APIRouter(tags=["sold cards"])


class ListingOut(BaseModel):
    title: str
    description: str
    """Both in English, for buyers on ebay.com. Only what is recorded about the copy."""
    condition: Condition | None
    """Null: not recorded, so the text says nothing about it."""
    ebay_condition: str | None
    """What to choose in eBay's form."""
    currency: Currency
    suggested_price: Result | None
    """The estimate, or null as long as a limit or a doubt speaks against it."""
    estimate: Result | None
    net: Result | None
    """What a sale at the estimate leaves after the user's usual fees."""
    limits: list[Limit]
    doubts: list[ReasonOut]
    is_low_for_ebay: bool
    """Sales on eBay were often higher than the source of this estimate says."""
    waits_for_grade: bool
    """It is in a grading submission."""


@router.get("/cards/{card_id}/listing")
def get_listing(card_id: UUID, actor: CurrentActor, db: Db) -> ListingOut:
    """An offer to copy into eBay by hand. Nothing is sent there, and nothing is stored."""
    found = offers.prepare(db, actor, card_id)
    return ListingOut(
        title=found.title,
        description=found.description,
        condition=found.condition,
        ebay_condition=EBAY_CONDITIONS[found.condition] if found.condition else None,
        currency=CURRENCY,
        suggested_price=found.price.suggested,
        estimate=found.price.estimate,
        net=found.net,
        limits=list(found.price.limits),
        doubts=[ReasonOut.model_validate(doubt) for doubt in found.price.doubts],
        is_low_for_ebay=found.is_low_for_ebay,
        waits_for_grade=found.waits_for_grade,
    )
