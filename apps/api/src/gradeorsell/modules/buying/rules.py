"""Is a raw card worth buying to have it graded, and for how much at most? Pure functions.

The formula, its assumptions and their limits are explained in docs/BUYING.md. Everything is in
one currency.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Literal, Self

from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.worth import SHARE_OF_RATE, Graded, Odds, odds_of
from gradeorsell.modules.pricing.analysis import RECENT_SALES, WIDE, is_of_one_day

ZERO, ONE = Decimal(0), Decimal(1)

type Upcharge = Callable[[Decimal], Decimal]
"""What the grading company adds when the card turns out to be worth this much."""

LEAST_GAIN = Decimal("0.5")
"""What a PSA 10 has to bring on everything that is paid, after all costs."""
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
Caution = Literal["estimate", "unsure", "raw_price", "too_new", "flood"]
"""Why no advice rests on it: the source's own estimate instead of sales, few or scattered sales, a
raw price that cannot be relied on, a new set, or many new tens."""
LEAST_SEEN = Decimal(75)
"""Since May 2026 the source of graded sales has hardly any sale under $50. The middle of what is
left is then too high: below this price it was 24% above a second source, and from here on 3%
below it."""
AHEAD = Decimal("1.25")
"""Of the months before. Ten sales can all be of one week, and six of them at a made up price."""
MONTHS_BEFORE = 3
ENOUGH_BEFORE = 3
"""Sales of these months. With fewer there is nothing to hold a price against, so it is not sure."""
BUSY = 360
"""Counted sales of a grade in 90 days, so four a day. The newest ten of such a card are always of
one day or two. Whoever wants to make up their price has to sell against all the others."""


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
    is_doubted: bool = False
    """Something speaks against it. One that is only not sure has too little behind it."""


@dataclass(frozen=True)
class Second:
    """The median of a PSA 10 at another source, which counts the sales by itself."""

    value: Decimal
    sales: int
    days: int
    source: str

    @property
    def is_enough(self) -> bool:
        """As many sales as a price of our own needs."""
        return self.sales >= ENOUGH_TENS and self.days <= RECENT_SALES.days


@dataclass(frozen=True)
class Terms:
    """What the buyer assumes and wants."""

    share_of_rate: Decimal = SHARE_OF_RATE
    least_gain: Decimal = LEAST_GAIN
    shipping: Decimal = ZERO
    """Of one card, from the seller."""
    ready_shipping: Decimal = ZERO
    """Of one that is in the hard case of a grading company."""
    tax_rate: Decimal = ZERO
    tax_from: Decimal = ZERO
    """Orders above it are taxed as a whole, with their shipping."""

    def landed(self, price: Decimal) -> Decimal:
        order = price + self.shipping
        return order * (ONE + self.tax_rate) if order > self.tax_from else order

    @property
    def for_ready(self) -> Self:
        return replace(self, shipping=self.ready_shipping)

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
    is_price_sound: bool = True


@dataclass(frozen=True)
class Gains:
    """What a 10 brings. It needs no more than the two prices."""

    caution: Caution | None
    gain: Decimal
    """What is won with a 10, as a part of everything that is paid."""
    most: Decimal
    """The highest price at which a 10 brings the gain that is wanted. Not above zero: none does."""
    paid: Decimal
    """For the card with shipping and tax, and for grading it."""
    if_ten: Decimal
    resale: Decimal
    """What a sale of a 10 leaves after its costs. Nothing that was paid is taken off."""
    most_ready: Decimal
    """The highest price of a copy that has its 10 already, at which such a sale loses nothing."""


@dataclass(frozen=True)
class Offer(Gains):
    """The same, and what the other grades bring."""

    odds: Odds
    ten_rate: Decimal
    """The share of tens among all copies that were graded."""
    profit: Decimal
    """On average over all grades, for a copy bought at the market price."""
    rate: Decimal
    """The average as a part of everything that is paid."""
    if_nine: Decimal
    if_lower: Decimal
    needed: Decimal | None
    """The chance of a 10 at which nothing is won or lost. None: a 10 does not pay either."""
    cushion: Decimal
    """How far the price of a 10 can fall until nothing is won. Negative: it loses already."""

    @property
    def own_ten(self) -> Decimal | None:
        """What a 10 costs on average when copies are graded until one gets it, and the others are
        sold. A ready one for less is the better way. None: nothing gets a 10."""
        return self.resale - self.profit / self.odds.ten if self.odds.ten else None


def careful_price(
    sales: Sequence[Sold], today: date, *, enough: int, quarter: int = 0
) -> Price | None:
    """The median of the last 90 days, or of the newest sales when these are lower.

    A card is sold months after it was bought, so a price that is falling counts as it is now,
    and one that is rising does not count yet. `sales` are the newest ones, and `quarter` is how
    many the source counted in 90 days.
    """
    newest = sorted(sales, key=lambda sale: sale.day, reverse=True)
    recent = [sale for sale in newest if today - sale.day <= RECENT_SALES]
    is_recent = len(recent) >= enough
    counted = recent if is_recent else newest
    used = [sale.amount for sale in counted]
    if len(used) < ENOUGH_NINES:
        return None
    middle = median(used)
    spread = median(abs(amount - middle) for amount in used)
    # Of three sales two are easily of one day, and of a busy card all ten.
    is_made_up = (
        len(used) >= ENOUGH_TENS
        and quarter < BUSY
        and is_of_one_day([sale.day for sale in counted])
    )
    is_doubted = spread > WIDE * middle or is_made_up
    return Price(
        value=min(middle, median(used[:NEWEST_SALES])),
        sales=len(used),
        is_sure=is_recent and not is_doubted,
        is_doubted=is_doubted,
    )


def held_against(price: Price | None, months: Sequence[Decimal], sales: int) -> Price | None:
    """The price of a 10, unsure where the source sees too little, and when it is far above what the
    source says of the whole months before, or when these say nothing.

    `sales` are those of these months.
    """
    if price is None:
        return None
    is_known = sales >= ENOUGH_BEFORE
    is_ahead = is_known and price.value > median(months) * AHEAD
    return replace(
        price,
        is_sure=price.is_sure and price.value >= LEAST_SEEN and is_known and not is_ahead,
        is_doubted=price.is_doubted or is_ahead,
    )


def confirmed(price: Price | None, second: Second | None) -> Price | None:
    """The price of a 10 beside what another source says of its sales.

    Two that agree make up for too few sales at one of them, and never for what speaks against the
    price. Two that do not agree cannot both be right. The lower one counts in any case.
    """
    if second is None or not second.is_enough:
        return price
    if price is None:
        return Price(second.value, second.sales, is_sure=False)
    low, high = sorted((price.value, second.value))
    is_doubted = price.is_doubted or high > low * AHEAD
    return Price(low, max(price.sales, second.sales), is_sure=not is_doubted, is_doubted=is_doubted)


def estimated(estimate: Decimal, second: Second | None) -> Price:
    """Of a card whose sales nobody has looked up yet. Real ones say more than an estimate; a few
    of them, or old ones, only lower it."""
    if second is None:
        return Price(estimate, 0, is_sure=False)
    value = second.value if second.is_enough else min(estimate, second.value)
    return Price(value, second.sales, is_sure=False)


def left(value: Decimal, costs: Costs, upcharge: Upcharge) -> Decimal:
    """Of a sale at this price, before what was paid."""
    return resale_of(value, costs) - upcharge(value)


def resale_of(value: Decimal, costs: Costs) -> Decimal:
    return max(value * (ONE - costs.selling_rate) - costs.selling_fixed, ZERO)


def estimate(price: Decimal, ten: Decimal, costs: Costs, upcharge: Upcharge, plan: Terms) -> Gains:
    """What a 10 at this price brings, for a card whose sales nobody has looked at yet."""
    ten_left = left(ten, costs, upcharge)
    paid = plan.landed(price) + costs.grading
    resale = resale_of(ten, costs)
    return Gains(
        caution="estimate",
        gain=(ten_left - paid) / paid,
        most=plan.price_for(ten_left / (ONE + plan.least_gain) - costs.grading),
        paid=paid,
        if_ten=ten_left - paid,
        resale=resale,
        most_ready=plan.for_ready.price_for(resale),
    )


def judge(card: Card, costs: Costs, upcharge: Upcharge, plan: Terms, today: date) -> Offer | None:
    """None when the price of a 10 or the grades are not known.

    `costs.grading` is for the raw price, and `upcharge` says what PSA adds at a higher value.
    """
    if card.ten is None or card.graded is None or not card.graded.is_enough:
        return None
    odds = odds_of(card.graded, plan.share_of_rate)
    lower = card.price * LOWER_GRADE
    nine = _nine(card, card.ten, lower)
    ten_left, nine_left, lower_left = (
        left(value, costs, upcharge) for value in (card.ten.value, nine, lower)
    )
    of_ten = estimate(card.price, card.ten.value, costs, upcharge, plan)
    paid = of_ten.paid
    brings = odds.ten * ten_left + odds.nine * nine_left + odds.lower * lower_left
    profit = brings - paid

    rest = ONE - odds.ten
    without = (odds.nine * nine_left + odds.lower * lower_left) / rest if rest else ZERO
    needed = None
    if ten_left > paid:
        needed = max(ZERO, (paid - without) / (ten_left - without)) if ten_left > without else ZERO
    from_tens = odds.ten * card.ten.value * (ONE - costs.selling_rate)
    return Offer(
        caution=_caution(card, today),
        gain=of_ten.gain,
        most=of_ten.most,
        odds=odds,
        ten_rate=card.graded.shares[0],
        profit=profit,
        rate=profit / paid,
        paid=paid,
        if_ten=of_ten.if_ten,
        resale=of_ten.resale,
        most_ready=of_ten.most_ready,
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


def _caution(card: Card, today: date) -> Caution | None:
    if card.ten is None or not card.ten.is_sure:
        return "unsure"
    if not card.is_price_sound:
        return "raw_price"
    if card.released_on and today - card.released_on < NEW_SET:
        return "too_new"
    if card.growth is not None and card.growth > FLOOD:
        return "flood"
    return None


def promise(price: Decimal, ten: Decimal, grading: Decimal, selling_rate: Decimal) -> Decimal:
    """The gain of a sure 10 before all costs are known, to choose what is asked about."""
    paid = price + grading
    return (ten * (ONE - selling_rate) - paid) / paid
