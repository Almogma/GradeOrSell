"""What each strategy would buy, without buying anything. Pure functions, in dollars.

A strategy only sees what was written down on that day, so it can be run again later on the same
information, also in another version. See docs/research/v2/09_SHADOW_TRADING_ENGINE.md.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from itertools import chain, zip_longest
from random import Random
from typing import Literal

from gradeorsell.modules.intelligence.budget import USUAL, Basket, Choice, Limits, fill

BUDGETS: tuple[Decimal, ...] = tuple(
    Decimal(amount) for amount in (20, 50, 100, 250, 500, 1000, 2500, 5000, 10000)
)
HIGH = 80
"""Of the score, from which a card stood in the best fifth of its market."""
CAREFUL = Limits(one_card=Decimal("0.15"), market=Decimal("0.5"), per_character=1, per_set=2)
DEARER = Decimal("1.05")
"""A buyer who sees another price the next day still pays so much of the first one."""
GRADED_AFTER = 180
"""Days until a card is back from the grading company and can be sold. A judgement."""

StrategyName = Literal[
    "heat",
    "undervalued",
    "undervalued_open",
    "grading",
    "grading_open",
    "long_term",
    "diversified",
    "random",
    "benchmark",
    "cash",
]


@dataclass(frozen=True)
class Candidate:
    """A card that could be bought on that day, and all that was known about it."""

    key: str
    pay: Decimal
    """What a copy in good condition is taken to cost: the market price, or the cheapest offer when
    all of them are dearer. The cheapest one alone is mostly a played copy."""
    cost: Decimal
    """With shipping and import tax."""
    market: str
    set_name: str
    characters: tuple[str, ...]
    heat: str | None = None
    place: float | None = None
    score: float | None = None
    margin: Decimal | None = None
    """What a careful sale at the value from real sales leaves, as a part of the cost."""
    grading_cost: Decimal | None = None
    """What grading adds to the cost."""
    grading_rate: Decimal | None = None
    """What grading brings on average, as a part of everything paid."""
    is_eligible: bool = False
    """For a sale: it passed every gate."""
    is_gradable: bool = False
    """The same for grading."""


Picker = Callable[[Sequence[Candidate], Random], Iterable[Candidate]]


@dataclass(frozen=True)
class Strategy:
    version: int
    pick: Picker
    """The best first."""
    limits: Limits = USUAL
    holds: int = 365
    """Days that it means to keep a card."""
    is_graded: bool = False
    has_gates: bool = False
    """Only cards that passed every gate, as the application itself would recommend them."""

    def takes(self, card: Candidate) -> bool:
        return not self.has_gates or (card.is_gradable if self.is_graded else card.is_eligible)


def _by(measure: Callable[[Candidate], Decimal | float | None], least: float) -> Picker:
    """Those above the limit, the highest first."""

    def pick(cards: Sequence[Candidate], _: Random) -> list[Candidate]:
        known = [(value, card) for card in cards if (value := measure(card)) is not None]
        return [
            card
            for value, card in sorted(known, key=lambda one: (-one[0], one[1].key))
            if value >= least
        ]

    return pick


def _emerging(cards: Sequence[Candidate], luck: Random) -> Iterable[Candidate]:
    return _by(lambda card: card.place, 0)([one for one in cards if one.heat == "emerging"], luck)


def _shuffled(cards: Sequence[Candidate], luck: Random) -> Iterable[Candidate]:
    found = sorted(cards, key=lambda card: card.key)
    luck.shuffle(found)
    return found


def _nothing(_: Sequence[Candidate], __: Random) -> Iterable[Candidate]:
    return ()


_undervalued = _by(lambda card: card.margin, 0.000001)
_grading = _by(lambda card: card.grading_rate, 0.000001)
_long_term = _by(lambda card: card.score, HIGH)


def _in_turn(cards: Sequence[Candidate], luck: Random) -> Iterable[Candidate]:
    """One of each strategy that looks at raw cards. Graded ones need another way of selling."""
    lists = [list(pick(cards, luck)) for pick in (_emerging, _undervalued, _long_term)]
    return dict.fromkeys(filter(None, chain.from_iterable(zip_longest(*lists))))


STRATEGIES: Mapping[StrategyName, Strategy] = {
    "heat": Strategy(1, _emerging, holds=90),
    "undervalued": Strategy(1, _undervalued, holds=90, has_gates=True),
    "grading": Strategy(1, _grading, holds=GRADED_AFTER, is_graded=True, has_gates=True),
    # The same without the gates. Whether the gates are worth anything shows in the difference.
    "undervalued_open": Strategy(1, _undervalued, holds=90),
    "grading_open": Strategy(1, _grading, holds=GRADED_AFTER, is_graded=True),
    "long_term": Strategy(1, _long_term),
    "diversified": Strategy(1, _in_turn, limits=CAREFUL),
    "random": Strategy(1, _shuffled),
    # Every card that could be bought, in equal parts. It has no list of its own.
    "benchmark": Strategy(1, _nothing),
    "cash": Strategy(1, _nothing),
}


def choose(strategy: Strategy, cards: Sequence[Candidate], budget: Decimal, seed: str) -> Basket:
    """The same cards for the same seed, on every machine."""
    # The seed only has to be repeatable. Nothing secret rests on it.
    luck = Random(seed)  # noqa: S311
    return fill(
        (
            Choice(
                card.key,
                cost_of(card, strategy),
                card.characters,
                card.set_name,
                card.market,
            )
            for card in strategy.pick([one for one in cards if strategy.takes(one)], luck)
        ),
        budget,
        strategy.limits,
    )


def cost_of(card: Candidate, strategy: Strategy) -> Decimal:
    return card.cost + ((card.grading_cost or Decimal(0)) if strategy.is_graded else Decimal(0))


Outcome = Literal["bought", "gone", "dearer", "no_money"]
"""The last one: the cards before it had become dearer, and nothing was left for it."""


def bought_for(pay: Decimal, next_look: Decimal | None) -> tuple[Outcome, Decimal | None]:
    """A card is chosen on one day and bought on the next, if anybody still offers it. The dearer
    one of both prices counts, so nothing is won by waiting."""
    if next_look is None:
        return "gone", None
    if next_look > pay * DEARER:
        return "dearer", None
    return "bought", max(pay, next_look)
