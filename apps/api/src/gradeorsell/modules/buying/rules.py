"""Is a raw card worth buying to have it graded, and for how much at most? Pure functions.

The formula, its assumptions and their limits are explained in docs/BUYING.md. Everything is in
one currency.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Literal

from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.pricing.analysis import RECENT_SALES, WIDE

ZERO, ONE = Decimal(0), Decimal(1)

SHARE_OF_RATE = Decimal("0.6")
"""Of PSA's rate of tens, what a copy bought unseen is given. An assumption: nobody publishes it."""
LEAST_RETURN = Decimal("0.5")
"""Of the money that is tied up for about half a year. The owner's choice, 2026-12-30."""
LOWER_GRADE = Decimal("0.5")
"""What is left of the raw price when a copy gets less than a 9."""

NEWEST_SALES = 5
ENOUGH_TENS = 5
"""Sales of a 10 in the last 90 days. With fewer, neither the price nor the way out is sure."""
ENOUGH_NINES = 3
NEW_SET = timedelta(days=90)
"""Prices of a new set usually fall while its first cards are being graded."""
FLOOD = Decimal("0.15")
"""Growth of the number of tens in 30 days, above which the price of today will hardly hold."""
NEAR = Decimal("0.8")
"""A card whose highest price to pay is this close to the market is worth waiting for."""

Verdict = Literal["buy", "bid", "too_new", "flood", "unsure", "no"]
"""buy: pays at the market price. bid: pays only a little below it.

too_new, flood, unsure: the numbers would pay, and there is a reason not to rely on them.
"""


@dataclass(frozen=True)
class Sold:
    day: date
    amount: Decimal


@dataclass(frozen=True)
class Price:
    value: Decimal
    sales: int
    """In the last 90 days, or in the year when it is of the year."""
    is_sure: bool


@dataclass(frozen=True)
class Terms:
    """What the buyer assumes and wants."""

    share_of_rate: Decimal = SHARE_OF_RATE
    least_return: Decimal = LEAST_RETURN
    shipping: Decimal = ZERO
    """Of one card, from the seller."""
    tax_rate: Decimal = ZERO
    tax_from: Decimal = ZERO
    """Orders above it are taxed as a whole, with their shipping."""

    def landed(self, price: Decimal) -> Decimal:
        order = price + self.shipping
        return order * (ONE + self.tax_rate) if order > self.tax_from else order

    def price_for(self, landed: Decimal) -> Decimal:
        """The highest price that costs no more than this in the end."""
        if landed <= self.tax_from:
            return landed - self.shipping
        return max(landed / (ONE + self.tax_rate), self.tax_from) - self.shipping


@dataclass(frozen=True)
class Card:
    price: Decimal
    """The market price of a raw copy."""
    ten: Price | None
    nine: Price | None
    graded: Graded | None
    growth: Decimal | None
    """Of the number of tens in 30 days. None: not known."""
    released_on: date | None


@dataclass(frozen=True)
class Odds:
    ten: Decimal
    nine: Decimal
    lower: Decimal


@dataclass(frozen=True)
class Offer:
    verdict: Verdict
    odds: Odds
    profit: Decimal
    """On average, for a copy bought at the market price."""
    rate: Decimal
    """The profit as a part of everything that is paid."""
    most: Decimal
    """The highest price to pay for the return that is wanted. Not above zero: no price is."""
    paid: Decimal
    """For the card with shipping and tax, and for grading it."""
    if_ten: Decimal
    if_nine: Decimal
    if_lower: Decimal
    needed: Decimal | None
    """The chance of a 10 at which nothing is won or lost. None: a 10 does not pay either."""
    cushion: Decimal
    """How far the price of a 10 can fall until nothing is won. Negative: it loses already."""


def careful_price(sales: Sequence[Sold], today: date, *, enough: int) -> Price | None:
    """The median of the last 90 days, or of the newest sales when these are lower.

    A card is sold months after it was bought, so a price that is falling counts as it is now,
    and one that is rising does not count yet.
    """
    newest = sorted(sales, key=lambda sale: sale.day, reverse=True)
    recent = [sale.amount for sale in newest if today - sale.day <= RECENT_SALES]
    is_recent = len(recent) >= enough
    used = recent if is_recent else [sale.amount for sale in newest]
    if len(used) < ENOUGH_NINES:
        return None
    middle = median(used)
    spread = median(abs(amount - middle) for amount in used)
    return Price(
        value=min(middle, median(used[:NEWEST_SALES])),
        sales=len(used),
        is_sure=is_recent and spread <= WIDE * middle,
    )


def odds_of(graded: Graded, share_of_rate: Decimal) -> Odds:
    """PSA's grades of this printing, with fewer tens, because people send their best copies.

    The tens that are taken away become nines and lower grades, as often as these two occur.
    """
    ten = min(ONE, graded.shares[0] * share_of_rate)
    others = graded.total - graded.ten
    nine = (ONE - ten) * (Decimal(graded.nine) / others if others else ONE)
    return Odds(ten, nine, ONE - ten - nine)


def judge(
    card: Card, costs: Costs, upcharge: Callable[[Decimal], Decimal], plan: Terms, today: date
) -> Offer | None:
    """None when the price of a 10 or the grades are not known.

    `costs.grading` is for the raw price, and `upcharge` says what PSA adds at a higher value.
    """
    if card.ten is None or card.graded is None or not card.graded.is_enough:
        return None
    odds = odds_of(card.graded, plan.share_of_rate)
    lower = card.price * LOWER_GRADE
    nine = _nine(card, card.ten, lower)

    def left(value: Decimal) -> Decimal:
        sold = value * (ONE - costs.selling_rate) - costs.selling_fixed
        return max(sold, ZERO) - upcharge(value)

    ten_left, nine_left, lower_left = left(card.ten.value), left(nine), left(lower)
    brings = odds.ten * ten_left + odds.nine * nine_left + odds.lower * lower_left
    paid = plan.landed(card.price) + costs.grading
    profit = brings - paid
    rate = profit / paid
    most = plan.price_for(brings / (ONE + plan.least_return) - costs.grading)

    rest = ONE - odds.ten
    without = (odds.nine * nine_left + odds.lower * lower_left) / rest if rest else ZERO
    needed = None
    if ten_left > paid:
        needed = max(ZERO, (paid - without) / (ten_left - without)) if ten_left > without else ZERO
    from_tens = odds.ten * card.ten.value * (ONE - costs.selling_rate)
    return Offer(
        verdict=_verdict(card, most, today),
        odds=odds,
        profit=profit,
        rate=rate,
        most=most,
        paid=paid,
        if_ten=ten_left - paid,
        if_nine=nine_left - paid,
        if_lower=lower_left - paid,
        needed=needed,
        cushion=min(ONE, profit / from_tens) if from_tens else -ONE,
    )


def _nine(card: Card, ten: Price, lower: Decimal) -> Decimal:
    """What a 9 counts as.

    The few sales of a 9 are often those of the first weeks, at several times the price of today.
    Such a price, and one above that of a 10, counts no more than the raw card does.
    """
    if card.nine is None:
        return lower
    if card.nine.is_sure and card.nine.value <= ten.value:
        return card.nine.value
    return min(card.nine.value, card.price)


def _verdict(card: Card, most: Decimal, today: date) -> Verdict:
    if most < card.price * NEAR or most <= ZERO:
        return "no"
    if card.ten is None or not card.ten.is_sure:
        return "unsure"
    if card.released_on and today - card.released_on < NEW_SET:
        return "too_new"
    if card.growth is not None and card.growth > FLOOD:
        return "flood"
    return "buy" if card.price <= most else "bid"


def can_pay(price: Decimal, ten: Decimal, grading: Decimal, selling_rate: Decimal) -> bool:
    """Whether a copy that surely gets a 10 would pay. If not, nothing else has to be asked."""
    return promise(price, ten, grading, selling_rate) > 0


def promise(price: Decimal, ten: Decimal, grading: Decimal, selling_rate: Decimal) -> Decimal:
    """The return of a sure 10, to ask about the best cards first."""
    paid = price + grading
    return (ten * (ONE - selling_rate) - paid) / paid
