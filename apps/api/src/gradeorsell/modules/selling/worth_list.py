"""The raw cards of a collection by whether now is a time to sell them."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.graded_sales import worth_list as grading
from gradeorsell.modules.graded_sales.worth_list import Pick
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.pricing import history
from gradeorsell.modules.recommendations.rules import market_reasons
from gradeorsell.modules.selling.worth import Offer, State, Year, judge
from gradeorsell.modules.submissions import service as submissions

Sort = Literal["net", "falling", "high"]
SHOWN: tuple[State, ...] = ("sell", "consider")
ZERO = Decimal(0)


@dataclass(frozen=True)
class Candidate:
    pick: Pick
    offer: Offer
    raw_value: Decimal | None
    net: Decimal | None
    """What selling one copy leaves after the fees. Both in the wanted currency."""
    year: Year | None

    @property
    def copies(self) -> int:
        return self.pick.row.item.copies

    @property
    def changes(self) -> dict[int, Decimal]:
        return self.pick.row.item.facts.changes


@dataclass(frozen=True)
class Total:
    copies: int
    net: Decimal


def search(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    least: Decimal = ZERO,
    state: State | None = None,
    sort: Sort = "net",
) -> tuple[list[Candidate], dict[State, Total]]:
    """Those of one state, or all with something that speaks for selling, and all totals.

    Copies that wait for a grade cannot be sold and are left out.
    """
    found = candidates(session, actor, settings, cards, currency, least=least)
    wanted = SHOWN if state is None else (state,)
    return (
        sorted(
            (item for item in found if item.offer.state in wanted),
            key=lambda item: _order(item, sort),
        ),
        _totals(found),
    )


def candidates(
    session: Session,
    actor: Actor,
    settings: Settings,
    cards: CardFilter,
    currency: Currency,
    *,
    least: Decimal = ZERO,
) -> list[Candidate]:
    """Every raw card that can be sold, whatever speaks for it."""
    picks = grading.judged(
        session,
        actor,
        settings,
        cards,
        currency,
        without=submissions.in_progress(session, actor),
    )
    years = _years(session, picks)
    rates = currencies.latest(session)
    copies: Counter[UUID] = Counter()
    for pick in picks:
        copies[pick.row.item.variant_id] += pick.row.item.copies

    def candidate(pick: Pick) -> Candidate:
        item = pick.row.item

        def converted(amount: Decimal | None) -> Decimal | None:
            return None if amount is None else rates.convert(amount, item.currency, currency)

        net = converted(item.advice.raw_net)
        year = years.get(item.product_id) if item.product_id else None
        offer = judge(
            net,
            least,
            pick.worth.verdict,
            market_reasons(item.facts),
            year,
            copies[item.variant_id],
        )
        return Candidate(pick, offer, converted(item.raw_value), net, year)

    return [candidate(pick) for pick in picks]


def _years(session: Session, picks: list[Pick]) -> dict[UUID, Year]:
    products = {pick.row.item.product_id for pick in picks} - {None}
    found = history.of_last_year(session, [item for item in products if item], utcnow())
    return {product_id: Year(*prices) for product_id, prices in found.items()}


def _totals(found: list[Candidate]) -> dict[State, Total]:
    totals: dict[State, Total] = {}
    for item in found:
        before = totals.get(item.offer.state, Total(0, ZERO))
        totals[item.offer.state] = Total(
            before.copies + item.copies, before.net + (item.net or ZERO) * item.copies
        )
    return totals


def _order(item: Candidate, sort: Sort) -> tuple[bool, Decimal, Decimal, UUID]:
    """What is not known comes last. Among equals, what leaves more comes first."""
    match sort:
        case "net":
            value = None if item.net is None else -item.net
        case "falling":
            value = item.changes.get(90)
        case "high":
            value = -item.year.of_high if item.year else None
    return value is None, value or ZERO, -(item.net or ZERO), item.pick.row.item.card_id
