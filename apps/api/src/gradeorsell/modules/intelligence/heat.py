"""What moves in the market now. It describes and forecasts nothing. Pure functions.

Heat is one number with one meaning: the place of a card's change in 30 days among all cards of its
market. The state is read off the changes by fixed limits. On past prices cards did worse after a
jump, not better, so none of this is a reason to buy.
See docs/research/v2/06_MARKET_HEAT_INTELLIGENCE.md.
"""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from statistics import median
from typing import Literal

from gradeorsell.modules.intelligence.places import places_of
from gradeorsell.modules.intelligence.signals import JUMP, LONG_JUMP

DAY, WEEK, MONTH, QUARTER = 1, 7, 30, 91
"""Days."""
SPIKE = Decimal("0.15")
"""In a week."""
WARM, SETTLED = Decimal("0.05"), Decimal("0.1")
COOLED = Decimal("-0.05")
TIMES = 3
"""A price that grew or shrank so many times in a month is mostly a mistake or one odd sale."""
FEWEST_CARDS = 5
"""Of a character, from which on their middle is about the character and not about one card."""

State = Literal["doubtful", "hype", "emerging", "cooling", "falling", "steady"]


@dataclass(frozen=True)
class Moved:
    """The change of a price since so many days ago. None: there was no price then."""

    key: Hashable
    characters: tuple[str, ...]
    day: Decimal | None
    week: Decimal | None
    month: Decimal | None
    quarter: Decimal | None


@dataclass(frozen=True)
class Heat:
    key: Hashable
    place: float | None
    """0 to 100: the share of its market that changed less in 30 days."""
    state: State | None
    """None: there is no price of a month ago."""


@dataclass(frozen=True)
class Pulse:
    """How many cards together moved."""

    cards: int
    """With a price of a month ago."""
    day: Decimal | None
    """The middle change."""
    week: Decimal | None
    month: Decimal | None
    rising: Decimal | None
    """The share of cards that rose in a month."""


def state_of(card: Moved) -> State | None:
    """The first one that fits."""
    if card.month is None:
        return None
    if not Decimal(1) / TIMES <= 1 + card.month <= TIMES:
        return "doubtful"
    week = card.week or Decimal(0)
    if card.month > JUMP or week > SPIKE or (card.quarter is not None and card.quarter > LONG_JUMP):
        return "hype"
    if card.month <= -SETTLED:
        return "falling"
    if card.quarter is not None:
        if card.month >= SETTLED and week >= 0 and _before(card) <= WARM:
            return "emerging"
        if card.month <= COOLED and _before(card) >= SETTLED:
            return "cooling"
    return "steady"


def _before(card: Moved) -> Decimal:
    """The change in the two months before the last one."""
    return (1 + (card.quarter or Decimal(0))) / (1 + (card.month or Decimal(0))) - 1


def heats(cards: Sequence[Moved]) -> list[Heat]:
    """Of one market."""
    places = places_of([None if card.month is None else float(card.month) for card in cards])
    return [
        Heat(card.key, place, state_of(card)) for card, place in zip(cards, places, strict=True)
    ]


def pulse(cards: Iterable[Moved]) -> Pulse:
    cards = list(cards)
    months = [card.month for card in cards if card.month is not None]
    return Pulse(
        cards=len(months),
        day=_middle(card.day for card in cards),
        week=_middle(card.week for card in cards),
        month=_middle(months),
        rising=Decimal(sum(change > 0 for change in months)) / len(months) if months else None,
    )


def by_character(cards: Iterable[Moved]) -> Mapping[str, Pulse]:
    """Only characters with enough cards. A card with two of them speaks for both."""
    of: dict[str, list[Moved]] = defaultdict(list)
    for card in cards:
        for name in card.characters:
            of[name].append(card)
    found = {name: pulse(its_cards) for name, its_cards in of.items()}
    return {name: one for name, one in found.items() if one.cards >= FEWEST_CARDS}


def _middle(changes: Iterable[Decimal | None]) -> Decimal | None:
    known = [change for change in changes if change is not None]
    return median(known) if known else None
