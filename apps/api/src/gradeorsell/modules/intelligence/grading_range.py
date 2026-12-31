"""What grading brings when nobody knows the chance of a 10. Pure functions, in dollars.

    average = sum(chance of a grade * net resale at this grade) - everything that is paid

PSA's rate of tens is of copies that people chose to send, so it is a limit and no chance. The
answer is therefore a range over careful, usual and hopeful assumptions, and grading "pays"
only when it does so with the careful ones. See docs/research/v2/08_GRADING_ECONOMICS_V2.md.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal, cast

from gradeorsell.modules.buying.rules import (
    LOWER_GRADE,
    Card,
    Offer,
    Price,
    Terms,
    Upcharge,
    judge,
    left,
)
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.worth import SHARE_OF_RATE
from gradeorsell.modules.submissions.own_share import WEIGHT, OwnShare

ZERO, ONE = Decimal(0), Decimal(1)

CaseName = Literal["careful", "usual", "hopeful"]

CAREFUL, HOPEFUL = Decimal("0.4"), Decimal("0.8")
"""Parts of PSA's rate of tens for a copy bought unseen. Judgements, like the 60% between them."""
TENTH = Decimal("1.28")
"""So many standard deviations below the middle lies the worst tenth."""
REJECTED: Mapping[CaseName, Decimal] = {
    "careful": Decimal("0.05"),
    "usual": Decimal("0.03"),
    "hopeful": Decimal("0.01"),
}
"""Copies that come back without a grade: trimmed, cleaned or not genuine. The fee is paid. PSA
publishes no rate, so these are judgements."""
PARCEL, SMALL_PARCEL = 20, 5
"""Cards that share the postage. The usual costs assume the first."""
FALL = Decimal("0.4")
"""As far as PSA 10 fell in the middle of our own sample in half a year, see BUYING_GRADED.md."""
ANY_DAY = date(2000, 1, 1)
"""It only decides about a caution, which nobody reads here."""

Change = Literal["ten_falls", "small_parcel", "tax_on_return", "nine_is_raw", "chance_is_careful"]
"""One assumption at a time is worse than usual: a 10 brings 40% less when the card is back, five
cards share the postage, import tax is due on the way back, a 9 is worth no more than the raw card,
and only 40% of PSA's rate."""
Verdict = Literal["pays", "depends", "loses"]


@dataclass(frozen=True)
class Result:
    chance: Decimal
    """Of a 10."""
    rejected: Decimal
    ten: Decimal
    """What a 10 sells for."""
    paid: Decimal
    average: Decimal
    """Over many copies, after everything."""
    worst: Decimal
    """A copy without a grade or with a low one."""

    @property
    def rate(self) -> Decimal:
        return self.average / self.paid


@dataclass(frozen=True)
class GradingRange:
    careful: Result
    usual: Result
    hopeful: Result
    sensitivity: tuple[tuple[Change, Decimal], ...]
    """The average when one assumption is worse than usual."""
    needed: Decimal | None
    """The chance of a 10 at which nothing is won, with everything else as usual."""
    limit: Decimal
    """PSA's rate of tens. No unseen copy has a better chance."""
    is_own: bool
    """The usual chance comes from the user's own results."""

    @property
    def verdict(self) -> Verdict:
        if self.careful.average > 0:
            return "pays"
        return "depends" if self.hopeful.average > 0 else "loses"


@dataclass(frozen=True)
class Question:
    card: Card
    ten_range: tuple[Decimal, Decimal]
    """Where a 10 usually sells."""
    costs: Costs
    """With the fee and the postage to the buyer."""
    fee: Decimal
    """The part of `costs.grading` that goes to the company. The rest is for the way."""
    upcharge: Upcharge
    terms: Terms
    own: OwnShare


def shares_of(own: OwnShare) -> tuple[Decimal, Decimal, Decimal]:
    """Parts of PSA's rate for the three cases, by the user's results when there are enough."""
    if not own.is_own:
        return CAREFUL, SHARE_OF_RATE, HOPEFUL
    counted = Decimal(own.tens) + WEIGHT * SHARE_OF_RATE
    spread = TENTH / counted.sqrt()
    return own.share * max(ZERO, ONE - spread), own.share, min(ONE, own.share * (ONE + spread))


def grading_range(question: Question) -> GradingRange | None:
    """None when the price of a 10 or the grades of the card are not known."""
    card = question.card
    if card.ten is None or card.graded is None or not card.graded.is_enough:
        return None
    careful, usual, hopeful = shares_of(question.own)
    low, high = question.ten_range
    middle = card.ten.value
    plain_nine = replace(question, card=replace(card, nine=_as_raw(card)))
    found: dict[CaseName, Result] = {
        # A 9 falls with the 10, and most buyers want none: it brings no more than the raw card.
        "careful": _result(plain_nine, careful, REJECTED["careful"], min(low, middle)),
        "usual": _result(question, usual, REJECTED["usual"], middle),
        "hopeful": _result(question, hopeful, REJECTED["hopeful"], max(high, middle)),
    }
    around = question.costs.grading - question.fee
    small = around * (Decimal(PARCEL) / SMALL_PARCEL - ONE)
    changed: Sequence[tuple[Change, Result]] = (
        ("ten_falls", _result(question, usual, REJECTED["usual"], middle * (ONE - FALL))),
        ("small_parcel", _result(_dearer(question, small), usual, REJECTED["usual"], middle)),
        (
            "tax_on_return",
            _result(
                _dearer(question, question.costs.grading * question.terms.tax_rate),
                usual,
                REJECTED["usual"],
                middle,
            ),
        ),
        ("nine_is_raw", _result(plain_nine, usual, REJECTED["usual"], middle)),
        ("chance_is_careful", _result(question, careful, REJECTED["usual"], middle)),
    )
    return GradingRange(
        **found,
        sensitivity=tuple((name, result.average) for name, result in changed),
        needed=_needed(question, middle),
        limit=card.graded.shares[0],
        is_own=question.own.is_own,
    )


def _as_raw(card: Card) -> Price | None:
    """None when no 9 was sold: it counts as a lower grade then."""
    return card.nine and replace(card.nine, value=min(card.nine.value, card.price))


def _dearer(question: Question, more: Decimal) -> Question:
    costs = question.costs
    return replace(question, costs=replace(costs, grading=costs.grading + more))


def _offer(question: Question, share: Decimal, ten: Decimal) -> Offer:
    price = cast(Price, question.card.ten)
    priced = replace(question.card, ten=replace(price, value=ten))
    terms = replace(question.terms, share_of_rate=share)
    # There is one, because `grading_range` asked for the price and the grades before.
    return cast(Offer, judge(priced, question.costs, question.upcharge, terms, ANY_DAY))


def _result(question: Question, share: Decimal, rejected: Decimal, ten: Decimal) -> Result:
    offer = _offer(question, share, ten)
    # Without a grade it is a raw card that somebody has looked at and refused.
    without = left(question.card.price * LOWER_GRADE, question.costs, question.upcharge)
    refused = without - offer.paid
    return Result(
        chance=offer.odds.ten * (ONE - rejected),
        rejected=rejected,
        ten=ten,
        paid=offer.paid,
        average=offer.profit * (ONE - rejected) + refused * rejected,
        worst=refused,
    )


def _needed(question: Question, ten: Decimal) -> Decimal | None:
    """As a chance among all copies that are sent."""
    offer = _offer(question, shares_of(question.own)[1], ten)
    rejected = REJECTED["usual"]
    rest = ONE - offer.odds.ten
    if_not = (offer.odds.nine * offer.if_nine + offer.odds.lower * offer.if_lower) / (rest or ONE)
    refused = left(question.card.price * LOWER_GRADE, question.costs, question.upcharge)
    refused -= offer.paid
    # (1 - r) * (p * ten + (1 - p) * if_not) + r * refused = 0
    if offer.if_ten <= if_not:
        return None
    chance = (-refused * rejected / (ONE - rejected) - if_not) / (offer.if_ten - if_not)
    return max(ZERO, chance * (ONE - rejected)) if chance <= ONE else None
