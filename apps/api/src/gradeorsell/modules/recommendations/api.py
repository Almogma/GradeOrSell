from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db, WholeMarket
from gradeorsell.core.money import Amount, Calculated, Currency, Ratio, Result
from gradeorsell.modules.grading.api import ExpectedResult
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.recommendations import past, service
from gradeorsell.modules.recommendations.rules import METHOD, Category, ReasonCode

router = APIRouter(tags=["recommendations"])


class _FromResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReasonOut(_FromResult):
    code: ReasonCode
    amount: Result | None
    fraction: Ratio | None
    days: int | None


class ScoresOut(_FromResult):
    """Each from 0 to 100, or null when nothing is known about it."""

    profitability: int | None
    market: int | None
    condition: int | None
    data_quality: int


class AdviceOut(_FromResult):
    category: Category
    reasons: list[ReasonOut]
    score: int | None
    """The opportunity score. Null as long as there is no expected result."""
    scores: ScoresOut
    raw_net: Result | None
    grading_cost: Calculated | None
    needed_top_value: Result | None
    """What the top grade must sell for to bring as much as selling raw."""
    top_value: Calculated | None
    upside: Result | None
    downside: Result | None
    expectation: ExpectedResult | None


class CardAdvice(BaseModel):
    method: str
    """The version of the rules in docs/RECOMMENDATIONS.md."""
    currency: Currency
    raw_value: Calculated | None
    is_own_scenario: bool
    """False: the usual costs were used, without odds."""
    advice: AdviceOut

    @classmethod
    def of(cls, found: service.Opportunity) -> "CardAdvice":
        return cls(
            method=METHOD,
            currency=found.currency,
            raw_value=found.raw_value,
            is_own_scenario=found.is_own_scenario,
            advice=AdviceOut.model_validate(found.advice),
        )


class OpportunityOut(BaseModel):
    card: CardOut
    copies: int
    """Copies of this printing that share this advice."""
    result: CardAdvice


class OpportunityPage(BaseModel):
    items: list[OpportunityOut]
    total: int
    counts: dict[Category, int]
    """By category, before the filter by category."""


class OpportunityQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    collection: UUID | None = None
    game: str | None = None
    category: Category | None = None
    min_gain: Amount | None = None
    max_loss: Amount | None = None
    min_return: Amount | None = None
    max_cost: Amount | None = None
    min_value: Amount | None = None
    max_value: Amount | None = None
    sort: service.SortKey = "score"
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0)] = 0


def with_cards(
    session: Session, actor: Actor, found: Sequence[service.Opportunity]
) -> list[OpportunityOut]:
    copies = inventory.get_many(session, actor, [item.card_id for item in found])
    return [
        OpportunityOut.model_construct(card=card, copies=item.copies, result=CardAdvice.of(item))
        for card, item in zip(describe(session, actor, copies), found, strict=True)
    ]


@router.get("/opportunities", dependencies=[WholeMarket])
def list_opportunities(
    query: Annotated[OpportunityQuery, Query()], actor: CurrentActor, db: Db
) -> OpportunityPage:
    """Ungraded cards, with what the rules say about each. Nothing here is a prediction."""
    found, counts = service.search(
        db,
        actor,
        service.Wanted(
            cards=inventory.CardFilter(
                search=query.q, collection_id=query.collection, game=query.game
            ),
            category=query.category,
            min_gain=query.min_gain,
            max_loss=query.max_loss,
            min_return=query.min_return,
            max_cost=query.max_cost,
            min_value=query.min_value,
            max_value=query.max_value,
        ),
        cast(Currency, actor.user.preferences.currency),
        sort=query.sort,
    )
    page = found[query.offset : query.offset + query.limit]
    return OpportunityPage.model_construct(
        items=with_cards(db, actor, page),
        total=len(found),
        counts=dict(counts),
    )


class PastAdviceOut(BaseModel):
    """An advice that was different from the one before it."""

    created_at: datetime
    method: str
    currency: Currency
    raw_value: Amount | None
    advice: AdviceOut


@router.get("/cards/{card_id}/advice/history")
def get_past_advice(card_id: UUID, actor: CurrentActor, db: Db) -> list[PastAdviceOut]:
    """From the newest. Recorded by the hourly check, only when the advice changed."""
    return [
        PastAdviceOut(
            created_at=item.created_at,
            method=item.method,
            currency=cast(Currency, item.currency),
            raw_value=item.facts.raw_value,
            advice=AdviceOut.model_validate(item.advice),
        )
        for item in past.of_card(db, actor, card_id)
    ]


@router.get("/cards/{card_id}/advice")
def get_advice(card_id: UUID, actor: CurrentActor, db: Db) -> CardAdvice:
    currency = cast(Currency, actor.user.preferences.currency)
    return CardAdvice.of(service.of_card(db, actor, card_id, currency))
