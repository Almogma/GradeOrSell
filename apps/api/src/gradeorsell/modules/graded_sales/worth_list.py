"""The ungraded cards that are worth sending to the grading company, and only those."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.graded_sales import prices
from gradeorsell.modules.graded_sales.prices import GradePrice, Row
from gradeorsell.modules.grading.worth import Result, Verdict, Worth, judge
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.submissions import service as submissions

Sort = Literal["return", "gain"]
WORTH: tuple[Verdict, ...] = ("safe", "likely")
SHOWN: tuple[Verdict, ...] = (*WORTH, "promising")
ZERO = Decimal(0)


@dataclass(frozen=True)
class Pick:
    row: Row
    worth: Worth
    share_of_rate: Decimal
    """Of the company's rate of tens, what a copy was given."""


@dataclass(frozen=True)
class Picks:
    picks: list[Pick]
    """Worth sending first, then those that wait for the shares."""
    counts: Counter[Verdict]
    """Of all cards that fit the filter, by printing."""
    copies: int
    cost: Decimal | None
    """Of grading all copies that are worth sending. None when a rate is missing."""


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    sort: Sort,
) -> Picks:
    found = judged(session, actor, settings, cards, currency)
    picks = [pick for pick in found if pick.worth.verdict in SHOWN]
    worth = [pick for pick in picks if pick.worth.verdict in WORTH]
    return Picks(
        picks=sorted(picks, key=lambda pick: _order(pick, sort)),
        counts=Counter(pick.worth.verdict for pick in found),
        copies=sum(pick.row.item.copies for pick in worth),
        cost=_cost(worth, currency, currencies.latest(session)),
    )


def judged(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    without: frozenset[UUID] = frozenset(),
) -> list[Pick]:
    """Every ungraded card that fits, whatever comes out of it."""
    rows, _ = prices.search(session, actor, settings, cards, currency, without=without)
    share = submissions.share_of_rate(session, actor).share
    return [Pick(row, _judge(row, share), share) for row in rows]


def of_card(
    session: Session, actor: Actor, settings: Settings, card_id: UUID, currency: Currency
) -> Pick:
    """The same for one card, whatever comes out of it."""
    found = recommendations.of_card(session, actor, card_id, currency)
    [row] = prices.rows_of(session, actor, settings, [found])
    share = submissions.share_of_rate(session, actor).share
    return Pick(row, _judge(row, share), share)


def _judge(row: Row, share: Decimal) -> Worth:
    ten, nine = map(_result, row.prices)
    advice = row.item.advice
    return judge(ten, nine, advice.raw_net, advice.grading_cost, row.graded, share)


def _result(price: GradePrice) -> Result | None:
    if price.versus_raw is None:
        return None
    return Result(price.versus_raw, is_sure=price.is_sure)


def _cost(picks: list[Pick], currency: Currency, rates: Rates) -> Decimal | None:
    total = ZERO
    for pick in picks:
        item = pick.row.item
        one = rates.convert(item.advice.grading_cost or ZERO, item.currency, currency)
        if one is None:
            return None
        total += one * item.copies
    return total


def _order(pick: Pick, sort: Sort) -> tuple[int, bool, Decimal, UUID]:
    """By group. In the last one there is no average, and the smallest needed chance is first."""
    worth = pick.worth
    value = worth.average_return if sort == "return" else worth.average
    group = SHOWN.index(worth.verdict)
    if value is None:
        return group, True, worth.needed_share or ZERO, pick.row.item.card_id
    return group, False, -value, pick.row.item.card_id
