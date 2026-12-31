"""Which whole cards to buy with a budget. Pure functions, all amounts in one currency.

The reasons for the limits and the method are in docs/research/PORTFOLIO_OPTIMIZATION.md.
"""

from collections import Counter, defaultdict
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from gradeorsell.modules.intelligence.outlook import Range

ZERO, ONE = Decimal(0), Decimal(1)
Risk = Literal["conservative", "balanced", "aggressive"]


@dataclass(frozen=True)
class Profile:
    least_score: float
    """The band of the backtest that a card has to be in."""
    aversion: Decimal
    """What a dollar lost in the worst tenth weighs, against one that is won in the middle."""
    card_share: Decimal
    """The most of the budget for one card."""
    market_share: Decimal
    """The most for one game in one language."""
    per_character: int
    per_set: int
    least_parts: int
    """Of the four parts of the score, how many have to be known."""


PROFILES: dict[Risk, Profile] = {
    "conservative": Profile(90, ONE, Decimal("0.15"), Decimal("0.6"), 1, 2, 4),
    "balanced": Profile(80, Decimal("0.25"), Decimal("0.25"), Decimal("0.7"), 1, 3, 3),
    "aggressive": Profile(80, ZERO, Decimal("0.5"), ONE, 2, 4, 3),
}
SMALL = Decimal(55)
"""In dollars, with shipping. One card of this cost is allowed at any budget, or a small one could
buy nothing."""
MOST_CARDS = 25
"""Each is one more to check, to keep and to sell."""
CONSIDERED = 150


@dataclass(frozen=True)
class Candidate:
    key: Hashable
    score: float
    cost: Decimal
    """Everything that is paid until the card is here."""
    net: Range
    """What is won after all costs, in money, by the past results of cards like it."""
    characters: tuple[str, ...]
    """A pair counts for the limit of each of the two."""
    set_name: str
    market: Hashable
    known_parts: int


@dataclass(frozen=True)
class Basket:
    cards: tuple[Candidate, ...]
    cost: Decimal
    left: Decimal
    net: Range
    """As if all cards did badly, usually or well together. Cards do move together."""


def is_worth(card: Candidate, profile: Profile) -> bool:
    return (
        card.score >= profile.least_score
        and card.known_parts >= profile.least_parts
        and _value(card, profile) > 0
    )


def choose(candidates: Sequence[Candidate], budget: Decimal, profile: Profile) -> Basket:
    """Whole cards, one of each. Nothing when no card is expected to bring more than it costs.

    It fills the basket from two orders, and then exchanges single cards while that helps. This is
    not always the best basket there is; a test compares it with trying all of them.
    """
    able = [card for card in candidates if card.cost <= budget and is_worth(card, profile)]
    able.sort(key=lambda card: (-card.score, card.cost))
    able = able[:CONSIDERED]
    orders = (
        sorted(able, key=lambda card: _value(card, profile) / card.cost, reverse=True),
        sorted(able, key=lambda card: _value(card, profile), reverse=True),
    )
    found = [_improved(_filled(order, budget, profile), able, budget, profile) for order in orders]
    best = max(found, key=lambda cards: _total(cards, profile))
    cost = sum((card.cost for card in best), ZERO)
    return Basket(
        cards=tuple(sorted(best, key=lambda card: card.score, reverse=True)),
        cost=cost,
        left=budget - cost,
        net=Range(
            low=sum((card.net.low for card in best), ZERO),
            middle=sum((card.net.middle for card in best), ZERO),
            high=sum((card.net.high for card in best), ZERO),
        ),
    )


def _value(card: Candidate, profile: Profile) -> Decimal:
    """Of cards with the same past results, the one that stands higher counts more."""
    worth = card.net.middle + profile.aversion * min(ZERO, card.net.low)
    return worth * Decimal(card.score) / 100


def _total(cards: Sequence[Candidate], profile: Profile) -> Decimal:
    return sum((_value(card, profile) for card in cards), ZERO)


def _fits(cards: Sequence[Candidate], budget: Decimal, profile: Profile) -> bool:
    if len(cards) > MOST_CARDS or sum((card.cost for card in cards), ZERO) > budget:
        return False
    one = max(SMALL, budget * profile.card_share)
    if any(card.cost > one for card in cards):
        return False
    markets: dict[Hashable, Decimal] = defaultdict(Decimal)
    for card in cards:
        markets[card.market] += card.cost
    return (
        all(cost <= max(one, budget * profile.market_share) for cost in markets.values())
        and max(Counter(name for card in cards for name in card.characters).values(), default=0)
        <= profile.per_character
        and max(Counter(card.set_name for card in cards).values(), default=0) <= profile.per_set
    )


def _filled(order: Sequence[Candidate], budget: Decimal, profile: Profile) -> list[Candidate]:
    cards: list[Candidate] = []
    for card in order:
        if _fits([*cards, card], budget, profile):
            cards.append(card)
    return cards


def _improved(
    cards: list[Candidate], able: Sequence[Candidate], budget: Decimal, profile: Profile
) -> list[Candidate]:
    """Adds or changes one card at a time, always the one that helps the most, until none does."""
    worth = {card.key: _value(card, profile) for card in able}
    while True:
        inside = {card.key for card in cards}
        others = [card for card in able if card.key not in inside]
        steps = [(worth[card.key], len(cards), card) for card in others]
        steps += [
            (worth[card.key] - worth[old.key], index, card)
            for index, old in enumerate(cards)
            for card in others
        ]
        better = sorted((step for step in steps if step[0] > 0), key=lambda step: -step[0])
        changed = ([*cards[:index], *cards[index + 1 :], card] for _, index, card in better)
        found = next((other for other in changed if _fits(other, budget, profile)), None)
        if found is None:
            return cards
        cards = found
