"""What became of the shadow portfolios. Pure functions, in dollars.

    net = (money kept + what a sale of every card would leave after its costs) / budget - 1

Beside it stands the value at market prices, which nobody can take home. A period that has not
passed has no numbers.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise

from gradeorsell.modules.intelligence.shadow import (
    GRADED_AFTER,
    Candidate,
    Outcome,
    Strategy,
    bought_for,
)

VERSION = 1
"""Of these rules. Results of another version stand beside the old ones."""
ZERO, ONE = Decimal(0), Decimal(1)
FIRST_LOOK = 1
HORIZONS = (7, 30, 90, 180, 365)
"""Days after which every card is looked at again."""
SLIP = Decimal("0.95")
"""Of the price that a sale brings after some haggling. A judgement."""
FEW_PERIODS = 3
"""Below it nothing can be said about a strategy, whatever its numbers are."""


@dataclass(frozen=True)
class Mark:
    """How a card stood on a later day."""

    price: Decimal | None
    """None: the source had no fresh price for it, or another source contradicted it."""
    pay: Decimal | None = None
    """What a copy would have cost. None: nobody offered one."""
    graded: Decimal | None = None
    """What a copy that was sent to be graded leaves on average, after its sale."""


@dataclass(frozen=True)
class Costs:
    """How prices become money. They come from the round, so that it stays what it was."""

    acquisition: Callable[[Decimal], Decimal]
    resale: Callable[[Decimal], Decimal]


@dataclass(frozen=True)
class Held:
    """A card of a portfolio on a later day."""

    key: str
    outcome: Outcome
    paid: Decimal = ZERO
    """Everything, also for grading."""
    fees: Decimal = ZERO
    """What did not go to the seller of the card."""
    marked: Decimal = ZERO
    """At the market price, without the costs of a sale."""
    net: Decimal = ZERO
    """After a sale. Nothing when nobody knows a price: it may be impossible to sell."""
    is_priced: bool = True


@dataclass(frozen=True)
class Result:
    """A portfolio on a later day. Changes and shares are parts of its budget."""

    net: Decimal
    marked: Decimal
    used: Decimal
    """The part of the money that was spent."""
    fees: Decimal
    """The part of the money that did not go to a seller."""
    bought: int
    missed: int
    """Gone or dearer on the next day, or the money was gone."""
    unpriced: int
    """Bought, and without a price on that day. They count as worth nothing in `net`."""
    lost: int
    """Bought, and sold for less than was paid."""


@dataclass(frozen=True)
class Order:
    """What became of the wish to buy a card."""

    key: str
    outcome: Outcome
    pay: Decimal = ZERO
    """To the seller."""
    paid: Decimal = ZERO


def order(
    keys: Iterable[str],
    budget: Decimal | None,
    strategy: Strategy,
    cards: Mapping[str, Candidate],
    first: Mapping[str, Mark],
    costs: Costs,
) -> list[Order]:
    """The best first, on the day after they were chosen, and never for more than there is. Without
    a budget there is always enough."""
    left, found = budget, []
    for key in keys:
        card, seen = cards[key], first.get(key)
        outcome, pay = bought_for(card.pay, seen.pay if seen else None)
        if pay is None:
            found.append(Order(key, outcome))
            continue
        grading = (card.grading_cost or ZERO) if strategy.is_graded else ZERO
        paid = costs.acquisition(pay) + grading
        if left is not None:
            if paid > left:
                found.append(Order(key, "no_money"))
                continue
            left -= paid
        found.append(Order(key, outcome, pay, paid))
    return found


def hold(one: Order, strategy: Strategy, mark: Mark | None, costs: Costs) -> Held:
    if one.outcome != "bought":
        return Held(one.key, one.outcome)
    fees = one.paid - one.pay
    price = mark.price if mark else None
    worth = mark.graded if mark else None
    if strategy.is_graded and worth is not None:
        return Held(one.key, one.outcome, one.paid, fees, marked=worth, net=worth)
    if strategy.is_graded or price is None:
        return Held(one.key, one.outcome, one.paid, fees, is_priced=False)
    net = costs.resale(price * SLIP)
    return Held(one.key, one.outcome, one.paid, fees, marked=price, net=net)


def result(
    keys: Iterable[str],
    budget: Decimal,
    strategy: Strategy,
    cards: Mapping[str, Candidate],
    first: Mapping[str, Mark],
    marks: Mapping[str, Mark],
    costs: Costs,
) -> Result:
    orders = order(keys, budget, strategy, cards, first, costs)
    return _sum_up([hold(one, strategy, marks.get(one.key), costs) for one in orders], budget)


def _sum_up(held: Sequence[Held], budget: Decimal) -> Result:
    bought = [card for card in held if card.outcome == "bought"]
    spent = sum((card.paid for card in bought), ZERO)
    return Result(
        net=(sum((card.net for card in bought), ZERO) - spent) / budget,
        marked=(sum((card.marked for card in bought), ZERO) - spent) / budget,
        used=spent / budget,
        fees=sum((card.fees for card in bought), ZERO) / budget,
        bought=len(bought),
        missed=len(held) - len(bought),
        unpriced=sum(not card.is_priced for card in bought),
        lost=sum(card.net < card.paid for card in bought),
    )


def benchmark(
    strategy: Strategy,
    cards: Mapping[str, Candidate],
    first: Mapping[str, Mark],
    marks: Mapping[str, Mark],
    costs: Costs,
) -> Result | None:
    """The same amount in every card that could be bought. None: there was none.

    It pays the same costs, so it asks whether choosing did better than not choosing.
    """
    held = [
        hold(one, strategy, marks.get(one.key), costs)
        for one in order(cards, None, strategy, cards, first, costs)
    ]
    # A part of one dollar in each, whatever the card costs.
    parts = [
        Held(
            card.key,
            card.outcome,
            ONE,
            card.fees / card.paid,
            card.marked / card.paid,
            card.net / card.paid,
            is_priced=card.is_priced,
        )
        if card.outcome == "bought"
        else card
        for card in held
    ]
    count = sum(card.outcome == "bought" for card in held)
    return _sum_up(parts, Decimal(count)) if count else None


@dataclass(frozen=True)
class Seen:
    """One portfolio of one round at one horizon."""

    made_on: date
    result: Result
    benchmark: Decimal | None
    """Its net change."""


@dataclass(frozen=True)
class Performance:
    days: int
    portfolios: int
    periods: int
    """That do not overlap. Portfolios of the same weeks go up and down together."""
    net: Decimal
    marked: Decimal
    ahead: Decimal | None
    """Of the same money in the benchmark, and the rest of it kept as cash as here. Otherwise a
    portfolio that hardly buys anything would look clever whenever cards lose money."""
    positive: Decimal
    """The share of portfolios that won something."""
    lowest: Decimal
    highest: Decimal
    used: Decimal
    """The share of the money that was spent."""
    fees: Decimal | None
    """Of what was spent."""
    bought: int
    missed: int
    """Gone or dearer on the next day, or the money was gone."""
    unpriced: int
    """Cards without a price on that day. They count as worth nothing in `net`."""
    lost: Decimal | None
    """The share of the cards that lost money. Each was a wrong recommendation."""

    @property
    def is_enough(self) -> bool:
        return self.periods >= FEW_PERIODS


def performance(seen: Sequence[Seen], days: int) -> Performance | None:
    """Of one strategy at one horizon."""
    if not seen:
        return None
    results = [one.result for one in seen]
    changes = [one.net for one in results]
    ahead = [
        one.result.net - one.benchmark * one.result.used
        for one in seen
        if one.benchmark is not None
    ]
    bought, used = sum(one.bought for one in results), _mean([one.used for one in results])
    return Performance(
        days=days,
        portfolios=len(seen),
        periods=periods((one.made_on for one in seen), days),
        net=_mean(changes),
        marked=_mean([one.marked for one in results]),
        ahead=_mean(ahead) if ahead else None,
        positive=Decimal(sum(change > 0 for change in changes)) / len(seen),
        lowest=min(changes),
        highest=max(changes),
        used=used,
        fees=_mean([one.fees for one in results]) / used if used else None,
        bought=bought,
        missed=sum(one.missed for one in results),
        unpriced=sum(one.unpriced for one in results),
        lost=Decimal(sum(one.lost for one in results)) / bought if bought else None,
    )


def periods(days: Iterable[date], length: int) -> int:
    """How many of them can stand one after the other."""
    count, free_from = 0, date.min
    for day in sorted(set(days)):
        if day >= free_from:
            count, free_from = count + 1, day + timedelta(days=length)
    return count


def drawdown(changes: Sequence[Decimal]) -> Decimal:
    """The deepest fall from an earlier height, as a part of that height. Only seen on the days on
    which the portfolio was looked at, so the true one can be deeper."""
    height, deepest = ONE, ZERO
    for change in changes:
        worth = 1 + change
        height = max(height, worth)
        deepest = max(deepest, 1 - worth / height)
    return deepest


def has_result(strategy: Strategy, days: int) -> bool:
    """A card that is still away to be graded cannot be sold, so there is nothing to measure."""
    return not strategy.is_graded or days >= GRADED_AFTER


def alike(rounds: Sequence[Iterable[str]]) -> Decimal | None:
    """The part of a portfolio that the next round chose again, on average. None: there is no pair.

    A strategy that changes its mind every week pays its costs every week.
    """
    pairs = [
        Decimal(len(set(earlier) & set(later))) / len(set(earlier) | set(later))
        for earlier, later in pairwise(rounds)
        if set(earlier) | set(later)
    ]
    return _mean(pairs) if pairs else None


def _mean(values: Sequence[Decimal]) -> Decimal:
    return sum(values, ZERO) / len(values)
