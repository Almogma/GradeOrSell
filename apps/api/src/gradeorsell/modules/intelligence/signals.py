"""How a raw card stands among the cards of its market, by signals that held on past prices.

Pure functions. What each part means, how it was tested and what failed the test is in
docs/research/MARKET_SCORING_FORMULAS.md. `scripts/research/backtest.py` runs this very code on past
weeks, so what was tested is what is shown.
"""

import re
from collections import defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from math import exp, log
from statistics import fmean, median
from typing import Literal

METHOD = 1

FOLLOWED = Decimal(5)
"""From this price on, a card says how the other cards of its character move."""
COMPARED = Decimal(10)
"""From this price on, a card counts for the breadth of a character and as a comparable."""
RANKED = Decimal(20)
"""Below it, shipping and fees eat what a raw card can gain."""
RANKED_TO = Decimal(2000)
SETTLED = timedelta(days=60)
OLD_ENOUGH = timedelta(days=365)
"""Cards of younger sets fell in all three markets and in both halves of the past prices."""
NEAR = Decimal("1.1")
"""Without an offer up to this many times the market price, nobody can buy at that price."""
JUMP = Decimal("0.25")
"""In 30 days. Cards did worse after it than others of the same market."""
FEWEST_PEERS = 4
"""Cards of the same rarity in the set, from which on their middle price says something."""
FEWEST_OTHERS = 3
"""Other cards of a character, from which on their change says something."""
DRAWN_TO_ZERO = 3
"""A character with few cards counts as if it had so many more without any premium."""
NEUTRAL = 50.0

Part = Literal["offers", "breadth", "character", "comparables"]
"""How near the cheapest offer is to the market price, how many cards of the character are worth
something, how these changed in 13 weeks, and the price against comparable cards."""
PARTS: tuple[Part, ...] = ("offers", "breadth", "character", "comparables")


@dataclass(frozen=True)
class Listing:
    """One printing in the price list of a market: a game in one language."""

    key: Hashable
    name: str
    set_name: str
    rarity: str
    finish: str
    price: Decimal
    low: Decimal | None
    """The cheapest offer in any condition."""
    released_on: date | None
    month_ago: Decimal | None
    quarter_ago: Decimal | None
    """13 weeks."""


@dataclass(frozen=True)
class Signal:
    key: Hashable
    score: float
    """0 to 100: the share of ranked cards of its market that stand lower."""
    parts: Mapping[Part, float]
    """Each from 0 to 100 among the same cards. 50 where it is not known."""
    unknown: tuple[Part, ...]
    character: str
    others: int
    """Cards of the character that count, without this one."""
    character_change: float | None
    """Of these others in 13 weeks, on average. 0.1 is 10% more."""
    comparable: Decimal | None
    """What cards like it cost. No forecast and no value."""
    peers: int
    jumped: bool


_BRACKETS = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")
_NUMBER = re.compile(r"\s-\s*\S*\d\S*")
# What stands beside the name of a Pokémon and does not make it another one.
_KINDS = re.compile(
    r"(?<![\w-])(?:ex|EX|GX|V|VMAX|VSTAR|LV\.X|BREAK|Radiant|Shining|Dark|Light|Mega|M|Alolan|"
    r"Galarian|Hisuian|Paldean|Star|Tag Team)(?![\w-])"
)


def shown_on(name: str) -> str:
    """Whom the card shows, as far as its name says it."""
    plain = _NUMBER.sub("", _BRACKETS.sub("", name))
    return " ".join(_KINDS.sub("", plain).split()).strip(" -&")


def character_of(name: str) -> str:
    """The same, to compare by."""
    return shown_on(name).casefold()


def version_of(name: str) -> str:
    """What the last brackets say, such as an alternate art. Empty for a plain card."""
    found = [part.strip("()[] ") for part in _BRACKETS.findall(name)]
    words = [part for part in found if not part.isdigit()]
    return words[-1].casefold() if words else ""


def rank(cards: Sequence[Listing], today: date) -> list[Signal]:
    """All cards of one market that can be ranked, the best first."""
    settled = [
        card
        for card in cards
        if card.price >= FOLLOWED and card.released_on and today - card.released_on >= SETTLED
    ]
    characters = {card.key: character_of(card.name) for card in settled}
    changes = _Others(
        (characters[card.key], log(card.price / card.quarter_ago))
        for card in settled
        if card.quarter_ago
    )
    compared = [card for card in settled if card.price >= COMPARED]
    breadth: dict[str, int] = defaultdict(int)
    for card in compared:
        breadth[characters[card.key]] += 1
    usual = _usual_prices(compared)
    premiums = _Others(
        (characters[card.key], log(card.price) - usual[card.key][0]) for card in compared
    )

    ranked = [card for card in compared if _can_be_ranked(card, today)]
    raw: dict[Part, list[float | None]] = {part: [] for part in PARTS}
    found = []
    for card in ranked:
        character = characters[card.key]
        own_change = log(card.price / card.quarter_ago) if card.quarter_ago else None
        others, change = changes.without(character, own_change)
        middle, peers = usual[card.key]
        cards_of_it, premium = premiums.without(character, log(card.price) - middle)
        fair = middle + premium * cards_of_it / (cards_of_it + DRAWN_TO_ZERO)
        is_moving = others >= FEWEST_OTHERS
        is_comparable = peers >= FEWEST_PEERS or cards_of_it >= FEWEST_OTHERS
        raw["offers"].append(log(card.low / card.price) if card.low else None)
        raw["breadth"].append(breadth[character])
        raw["character"].append(change if is_moving else None)
        raw["comparables"].append(fair - log(card.price) if is_comparable else None)
        found.append(
            (
                breadth[character] - 1,
                exp(change) - 1 if is_moving else None,
                Decimal(exp(fair)) if is_comparable else None,
                peers,
            )
        )
    parts = {part: _percentiles(values) for part, values in raw.items()}
    means = [fmean(parts[part][index] for part in PARTS) for index in range(len(ranked))]
    scores = _percentiles(means)
    signals = [
        Signal(
            key=card.key,
            score=scores[index],
            parts={part: parts[part][index] for part in PARTS},
            unknown=tuple(part for part in PARTS if raw[part][index] is None),
            character=characters[card.key],
            others=others,
            character_change=change,
            comparable=fair_price,
            peers=peers,
            jumped=card.month_ago is not None and card.price > card.month_ago * (1 + JUMP),
        )
        for index, (card, (others, change, fair_price, peers)) in enumerate(
            zip(ranked, found, strict=True)
        )
    ]
    return sorted(signals, key=lambda signal: signal.score, reverse=True)


def _can_be_ranked(card: Listing, today: date) -> bool:
    return (
        RANKED <= card.price <= RANKED_TO
        and card.released_on is not None
        and today - card.released_on >= OLD_ENOUGH
        and card.low is not None
        and 0 < card.low <= card.price * NEAR
    )


class _Others:
    """The mean over the other cards of a character, so that no card speaks for itself."""

    def __init__(self, values: Iterable[tuple[str, float]]) -> None:
        self._sum: dict[str, float] = defaultdict(float)
        self._count: dict[str, int] = defaultdict(int)
        for character, value in values:
            self._sum[character] += value
            self._count[character] += 1

    def without(self, character: str, own: float | None) -> tuple[int, float]:
        """How many others there are, and their mean. `own` is None for one that is not in it."""
        count = self._count.get(character, 0) - (own is not None)
        if count <= 0:
            return 0, 0.0
        return count, (self._sum[character] - (own or 0.0)) / count


def _usual_prices(cards: Sequence[Listing]) -> dict[Hashable, tuple[float, int]]:
    """The logarithm of the middle price of the same rarity, finish and version, and of how many.

    Of the same set where it has enough of them, else of the whole market.
    """

    def middles(key: Callable[[Listing], Hashable]) -> dict[Hashable, tuple[float, int]]:
        groups: dict[Hashable, list[float]] = defaultdict(list)
        for card in cards:
            groups[key(card)].append(log(card.price))
        return {name: (median(prices), len(prices)) for name, prices in groups.items()}

    kind = {card.key: (card.rarity, card.finish, version_of(card.name)) for card in cards}
    in_set = middles(lambda card: (card.set_name, kind[card.key]))
    in_market = middles(lambda card: kind[card.key])
    found = {}
    for card in cards:
        near = in_set[card.set_name, kind[card.key]]
        found[card.key] = near if near[1] >= FEWEST_PEERS else in_market[kind[card.key]]
    return found


def _percentiles(values: Sequence[float | None]) -> list[float]:
    """The place of each among those that are known, from 0 to 100. Equal ones share a place."""
    known = sorted(value for value in values if value is not None)
    places: dict[float, float] = {}
    start = 0
    while start < len(known):
        end = start
        while end < len(known) and known[end] == known[start]:
            end += 1
        places[known[start]] = (start + 1 + end) / 2 / len(known) * 100
        start = end
    return [NEUTRAL if value is None else places[value] for value in values]
