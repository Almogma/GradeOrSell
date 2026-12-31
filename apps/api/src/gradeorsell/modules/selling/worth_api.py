from decimal import Decimal
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from gradeorsell.api_deps import Config, CurrentActor, Db, WholeMarket
from gradeorsell.core.money import Amount, Calculated, Currency, Ratio, Result
from gradeorsell.modules.grading.worth import Verdict
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.recommendations.api import ReasonOut
from gradeorsell.modules.selling import worth_list
from gradeorsell.modules.selling.worth import Signal, State

router = APIRouter(tags=["sold cards"])


class SellRow(BaseModel):
    card: CardOut
    copies: int
    """Of the same printing, without those that wait for a grade."""
    raw_value: Calculated | None
    net: Result | None
    """What selling one copy leaves after the fees."""
    state: State
    signals: list[Signal]
    """What speaks for selling now. Facts about the past, not a prediction."""
    doubts: list[ReasonOut]
    """What to look at before believing the price."""
    grading: Verdict
    """Whether sending it is worth it, by the rules of /worth-grading."""
    change_30: Ratio | None
    change_90: Ratio | None
    """How the estimate changed. 0.1 is 10% more."""
    of_high: Ratio | None
    """The estimate as a part of its highest in a year. Null: not known for a whole year."""


class SellTotal(BaseModel):
    copies: int
    net: Result


class WorthSelling(BaseModel):
    items: list[SellRow]
    total: int
    totals: dict[State, SellTotal]
    """Of all raw cards that fit the search, by state."""
    currency: Currency


class SellQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    collection: UUID | None = None
    game: str | None = None
    min_net: Amount = Decimal(0)
    """Leave out what brings less. In the user's currency."""
    state: State | None = None
    """Without it: sell and consider."""
    sort: worth_list.Sort = "net"
    limit: Annotated[int, Field(ge=1, le=100)] = 25
    offset: Annotated[int, Field(ge=0)] = 0


@router.get("/worth-selling", dependencies=[WholeMarket])
def list_worth_selling(
    query: Annotated[SellQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> WorthSelling:
    """The raw cards for which something speaks for selling now, and what a sale leaves."""
    currency = cast(Currency, actor.user.preferences.currency)
    found, totals = worth_list.search(
        db,
        actor,
        settings,
        inventory.CardFilter(search=query.q, collection_id=query.collection, game=query.game),
        currency,
        least=query.min_net,
        state=query.state,
        sort=query.sort,
    )
    page = found[query.offset : query.offset + query.limit]
    copies = inventory.get_many(db, actor, [item.pick.row.item.card_id for item in page])
    return WorthSelling.model_construct(
        items=[
            SellRow.model_construct(
                card=card,
                copies=item.copies,
                raw_value=item.raw_value,
                net=item.net,
                state=item.offer.state,
                signals=list(item.offer.signals),
                doubts=[ReasonOut.model_validate(doubt) for doubt in item.offer.doubts],
                grading=item.pick.worth.verdict,
                change_30=item.changes.get(30),
                change_90=item.changes.get(90),
                of_high=item.year.of_high if item.year else None,
            )
            for card, item in zip(describe(db, actor, copies), page, strict=True)
        ],
        total=len(found),
        totals={
            state: SellTotal.model_construct(copies=total.copies, net=total.net)
            for state, total in totals.items()
        },
        currency=currency,
    )
