"""What each ungraded card sells for as a top grade, and whether grading it can pay."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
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
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing.sale_values import Summary
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.service import Opportunity, Wanted

SHOWN = (Decimal(10), Decimal(9))

State = Literal["pays_at_9", "pays_at_10", "does_not_pay", "unknown"]
"""Against selling raw, after all costs. Unknown: a price or a cost is missing."""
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


@dataclass(frozen=True)
class Row:
    item: Opportunity
    prices: tuple[GradePrice, ...]
    state: State
    why: Why | None


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    state: Literal["pays", "does_not_pay", "unknown"] | None = None,
    sort: Sort = "gain",
) -> tuple[list[Row], Counter[State]]:
    """All that fit, and how many there are of each state before that filter."""
    found, _ = recommendations.search(session, actor, Wanted(cards=cards), currency, sort="needed")
    links = {
        link.variant_id: link
        for link in session.scalars(
            select(SaleLink).where(SaleLink.workspace_id == actor.workspace_id)
        )
    }
    summaries = sales.all_summaries(session, actor, utcnow().date())
    rates = currencies.latest(session)
    rows = [
        _row(
            item,
            summaries.get(item.variant_id, ()),
            links.get(item.variant_id),
            rates,
            is_collected=is_on(settings) and item.company == "PSA",
        )
        for item in found
    ]
    counts = Counter(row.state for row in rows)
    if state is not None:
        rows = [row for row in rows if _group(row.state) == state]
    return sorted(rows, key=lambda row: _order(row, sort)), counts


def _group(state: State) -> str:
    return "pays" if state in ("pays_at_9", "pays_at_10") else state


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
    state: State
    if nine.versus_raw is not None and nine.versus_raw > 0:
        state = "pays_at_9"
    elif ten.versus_raw is None:
        state = "unknown"
    else:
        state = "pays_at_10" if ten.versus_raw > 0 else "does_not_pay"
    why = None if ten.value is not None else _why(ten, link, is_collected=is_collected)
    return Row(item, prices, state, why)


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
    )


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


def _order(row: Row, sort: Sort) -> tuple[bool, Decimal, UUID]:
    """The highest first, and what is not known last."""
    ten = row.prices[0]
    value = {"gain": ten.versus_raw, "value": row.item.raw_value, "price": ten.value}[sort]
    return value is None, -(value or Decimal(0)), row.item.card_id
