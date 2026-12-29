"""What each ungraded card sells for as a top grade, and whether grading it can pay."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.graded_sales.service import is_on
from gradeorsell.modules.grading.worth import Graded, tied_up
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing.analysis import Confidence
from gradeorsell.modules.pricing.sale_values import Summary
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.service import Opportunity, Wanted

SHOWN = (Decimal(10), Decimal(9))

State = Literal["pays_at_9", "pays_at_10", "may_pay", "does_not_pay", "unknown"]
"""Against selling raw, after all costs. Unknown: a price or a cost is missing.

May pay: only at a price that is not sure, because its sales are few, old or far apart.
"""
StateGroup = Literal["pays", "may_pay", "does_not_pay", "unknown"]
Why = Literal["not_checked", "on_its_way", "few_sales", "no_sales", "unclear", "off"]
"""Why the price of the top grade is missing."""
Sort = Literal["gain", "value", "price"]


@dataclass(frozen=True)
class GradePrice:
    grade: Decimal
    value: Decimal | None
    """None: not enough sales for a value. The range can still be known."""
    low: Decimal | None
    high: Decimal | None
    """Of the few sales, when there is no value."""
    sales: int
    days: int | None
    newest: date | None
    source: str
    """Who took the median. Empty: it is of the sales in this application."""
    versus_raw: Decimal | None
    """What it leaves after grading and selling, against selling raw."""
    rate: Decimal | None = None
    """The same as a part of what is tied up: selling raw and the costs of grading."""
    confidence: Confidence | None = None
    """In the median. None without one, and for what the user typed."""
    population: int | None = None
    """How many copies the company gave this grade. None: not known, which is not zero."""

    @property
    def is_sure(self) -> bool:
        return self.confidence is None or self.confidence.is_sure

    @property
    def pays(self) -> bool:
        return self.versus_raw is not None and self.versus_raw > 0


@dataclass(frozen=True)
class Row:
    item: Opportunity
    prices: tuple[GradePrice, ...]
    state: State
    why: Why | None
    graded: Graded | None = None
    """How often PSA gave the top grades to this printing."""

    @property
    def population(self) -> int | None:
        """All copies that the company graded."""
        return self.graded.total if self.graded else None


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    state: StateGroup | None = None,
    sort: Sort = "gain",
) -> tuple[list[Row], Counter[State]]:
    """All that fit, and how many there are of each state before that filter."""
    found, _ = recommendations.search(session, actor, Wanted(cards=cards), currency, sort="needed")
    rows = rows_of(session, actor, settings, found)
    counts = Counter(row.state for row in rows)
    if state is not None:
        rows = [row for row in rows if _group(row.state) == state]
    return sorted(rows, key=lambda row: _order(row, sort)), counts


def rows_of(
    session: Session, actor: Actor, settings: Settings, found: Sequence[Opportunity]
) -> list[Row]:
    links = {
        link.variant_id: link
        for link in session.scalars(
            select(SaleLink).where(SaleLink.workspace_id == actor.workspace_id)
        )
    }
    summaries = sales.all_summaries(session, actor, utcnow().date())
    rates = currencies.latest(session)
    return [
        _row(
            item,
            summaries.get(item.variant_id, ()),
            links.get(item.variant_id),
            rates,
            is_collected=is_on(settings) and item.company == "PSA",
        )
        for item in found
    ]


def _group(state: State) -> StateGroup:
    return "pays" if state == "pays_at_9" or state == "pays_at_10" else state


def _row(
    item: Opportunity,
    summaries: Sequence[Summary],
    link: SaleLink | None,
    rates: Rates,
    *,
    is_collected: bool,
) -> Row:
    evaluation = item.facts.evaluation
    gains: Mapping[Decimal | None, Decimal | None] = (
        {
            outcome.grade: net.versus_raw
            for outcome, net in zip(item.scenario.outcomes, evaluation.outcomes, strict=True)
        }
        if evaluation
        else {}
    )
    prices = tuple(_price(item, grade, summaries, gains.get(grade), rates) for grade in SHOWN)
    ten, nine = prices
    why = None if ten.value is not None else _why(ten, link, is_collected=is_collected)
    graded = Graded(**link.graded) if link and link.graded and item.company == "PSA" else None
    if graded:
        prices = (
            replace(ten, population=graded.ten),
            replace(nine, population=graded.nine),
        )
    return Row(item, prices, _state(ten, nine), why, graded)


def _state(ten: GradePrice, nine: GradePrice) -> State:
    if nine.pays and nine.is_sure:
        return "pays_at_9"
    if ten.pays and ten.is_sure:
        return "pays_at_10"
    if nine.pays or ten.pays:
        return "may_pay"
    return "unknown" if ten.versus_raw is None else "does_not_pay"


def _price(
    item: Opportunity,
    grade: Decimal,
    summaries: Sequence[Summary],
    versus_raw: Decimal | None,
    rates: Rates,
) -> GradePrice:
    typed = next((one.value for one in item.scenario.outcomes if one.grade == grade), None)
    if (known := item.graded.get(grade)) and typed is None:
        return GradePrice(
            grade=grade,
            value=known.value,
            low=None,
            high=None,
            sales=known.sales,
            days=known.days,
            newest=known.newest,
            source=known.source,
            versus_raw=versus_raw,
            rate=_rate(item, versus_raw),
            confidence=known.confidence,
        )
    few = next(
        (
            found
            for found in summaries
            if found.bucket.grading_company == item.company and found.bucket.grade == grade
        ),
        None,
    )
    low = high = None
    if few and typed is None:
        low = rates.convert(few.low, few.bucket.currency, item.currency)
        high = rates.convert(few.high, few.bucket.currency, item.currency)
    return GradePrice(
        grade=grade,
        # What the user typed into the scenario of this copy counts before everything.
        value=typed,
        low=low,
        high=high,
        sales=few.recent if few and typed is None else 0,
        days=None,
        newest=few.newest if few and typed is None else None,
        source="",
        versus_raw=versus_raw,
        rate=_rate(item, versus_raw),
    )


def _rate(item: Opportunity, versus_raw: Decimal | None) -> Decimal | None:
    raw_net, cost = item.advice.raw_net, item.advice.grading_cost
    if versus_raw is None or raw_net is None or cost is None:
        return None
    stake = tied_up(raw_net, cost)
    return versus_raw / stake if stake else None


def _why(ten: GradePrice, link: SaleLink | None, *, is_collected: bool) -> Why:
    if ten.low is not None:
        return "few_sales"
    if not is_collected:
        return "off"
    if link is None:
        return "not_checked"
    if link.entry is not None:
        return "no_sales" if link.checked_at else "on_its_way"
    return "unclear" if link.status == "review" else "no_sales"


_RANKS: dict[StateGroup, int] = {"pays": 0, "may_pay": 1, "does_not_pay": 2, "unknown": 3}


def _order(row: Row, sort: Sort) -> tuple[int, bool, Decimal, UUID]:
    """The highest first and what is not known last. A price that is not sure never leads."""
    ten, nine = row.prices
    rank = 0
    match sort:
        case "gain":
            rank = _RANKS[_group(row.state)]
            is_by_nine = ten.versus_raw is None or (row.state == "pays_at_9" and not ten.is_sure)
            value = nine.versus_raw if is_by_nine else ten.versus_raw
        case "price":
            rank = 0 if ten.is_sure else 1
            value = ten.value
        case "value":
            value = row.item.raw_value
    # Without a value it comes after everything, also after what is not sure.
    return (
        (rank if value is not None else 9),
        value is None,
        -(value or Decimal(0)),
        row.item.card_id,
    )
