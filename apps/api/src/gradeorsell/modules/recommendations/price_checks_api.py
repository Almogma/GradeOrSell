from decimal import Decimal
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Currency, Result
from gradeorsell.modules.inventory.values import Grade, GradingCompany
from gradeorsell.modules.recommendations import price_checks
from gradeorsell.modules.recommendations.api import OpportunityOut, with_cards
from gradeorsell.modules.recommendations.price_checks import Verdict

router = APIRouter(tags=["recommendations"])


class PriceTask(BaseModel):
    opportunity: OpportunityOut
    company: GradingCompany
    grade: Grade
    needed: Result
    """What this grade must sell for to bring as much as selling raw."""
    times: Result
    """The same, as a multiple of the raw value."""
    level: str | None
    """The level of the company's price list that this includes. Null: the user's own fee."""


class PriceTasks(BaseModel):
    items: list[PriceTask]
    total: int
    answered: int
    """Looked up lately without a price to record, so not asked again yet."""
    needs_costs: bool
    """Nothing can be worked out before the user fills in the grading costs."""


class Answer(BaseModel):
    verdict: Verdict


class Answered(BaseModel):
    id: UUID


@router.get("/price-checks")
def list_price_checks(
    actor: CurrentActor,
    db: Db,
    max_times: Annotated[int | None, Query(ge=1, le=100)] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PriceTasks:
    """Graded prices worth looking up, those that need the smallest rise first."""
    currency = cast(Currency, actor.user.preferences.currency)
    found = price_checks.list_open(
        db, actor, currency, max_times=None if max_times is None else Decimal(max_times)
    )
    page = found.open[offset : offset + limit]
    cards = with_cards(db, actor, [task.item for task in page])
    return PriceTasks.model_construct(
        items=[
            PriceTask.model_construct(
                opportunity=card,
                company=task.item.company,
                grade=task.grade,
                needed=task.needed,
                times=task.times,
                level=task.item.top_level,
            )
            for card, task in zip(cards, page, strict=True)
        ],
        total=len(found.open),
        answered=found.answered,
        needs_costs=found.needs_costs,
    )


@router.post("/cards/{card_id}/price-checks", status_code=status.HTTP_201_CREATED)
def answer_price_check(card_id: UUID, body: Answer, actor: CurrentActor, db: Db) -> Answered:
    """Looked it up, and there is no price to record. It holds for every copy of the printing."""
    currency = cast(Currency, actor.user.preferences.currency)
    return Answered(id=price_checks.answer(db, actor, card_id, body.verdict, currency).id)


@router.delete("/price-checks/{check_id}", status_code=status.HTTP_204_NO_CONTENT)
def take_back_price_check(check_id: UUID, actor: CurrentActor, db: Db) -> None:
    price_checks.take_back(db, actor, check_id)
