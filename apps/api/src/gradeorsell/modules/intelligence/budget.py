"""Which whole cards fit a budget, among those that passed every gate. Pure functions, in dollars.

It fills nothing up. Cards are taken in the order in which they come, and money for which nothing is
left stays money. There is no forecast in it and no promise of a gain.
"""

from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Limit = Literal["budget", "one_card", "market", "character", "set", "most_cards"]
"""Why a card that passed the gates is not in the basket."""


@dataclass(frozen=True)
class Limits:
    one_card: Decimal
    """The most of the budget for one card."""
    market: Decimal
    """The most for one game in one language."""
    per_character: int
    per_set: int
    most_cards: int = 25
    """Each is one more to check, to keep and to sell."""


USUAL = Limits(Decimal("0.25"), Decimal("0.7"), 1, 3)
SMALL = Decimal(50)
"""Below it the limits by share would allow no card at all, so one card may take everything."""


@dataclass(frozen=True)
class Choice:
    key: Hashable
    cost: Decimal
    """Everything that is paid until the card is here."""
    characters: tuple[str, ...]
    set_name: str
    market: Hashable


@dataclass(frozen=True)
class Basket:
    cards: tuple[Choice, ...]
    cost: Decimal
    left: Decimal
    refused: dict[Limit, int]
    """How many cards did not fit, by the first limit that they met."""


def fill(choices: Iterable[Choice], budget: Decimal, limits: Limits = USUAL) -> Basket:
    """`choices` have the best one first."""
    taken: list[Choice] = []
    spent = Decimal(0)
    markets: dict[Hashable, Decimal] = defaultdict(Decimal)
    characters: Counter[str] = Counter()
    sets: Counter[str] = Counter()
    refused: Counter[Limit] = Counter()
    one_card = budget if budget <= SMALL else max(SMALL, budget * limits.one_card)
    one_market = max(one_card, budget * limits.market)

    def limit_of(card: Choice) -> Limit | None:
        checks: tuple[tuple[bool, Limit], ...] = (
            (len(taken) >= limits.most_cards, "most_cards"),
            (card.cost > one_card, "one_card"),
            (spent + card.cost > budget, "budget"),
            (markets[card.market] + card.cost > one_market, "market"),
            (
                any(characters[name] >= limits.per_character for name in card.characters),
                "character",
            ),
            (sets[card.set_name] >= limits.per_set, "set"),
        )
        return next((limit for is_met, limit in checks if is_met), None)

    for card in choices:
        if limit := limit_of(card):
            refused[limit] += 1
            continue
        taken.append(card)
        spent += card.cost
        markets[card.market] += card.cost
        characters.update(set(card.characters))
        sets[card.set_name] += 1
    return Basket(tuple(taken), spent, budget - spent, dict(refused))
