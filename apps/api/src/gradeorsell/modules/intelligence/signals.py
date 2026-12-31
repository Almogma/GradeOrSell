"""How a raw card stands among the cards of its market, by signals that held on past prices.

Pure functions. What each part means, how it was tested and what failed the test is in
docs/research/MARKET_SCORING_FORMULAS.md. `scripts/research/backtest.py` runs this very code on past
weeks, so what was tested is what is shown.
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from math import exp, log
from statistics import fmean, median
from typing import Literal

from gradeorsell.modules.intelligence.identity import (
    characters_of,
    oddity_of,
    out_since,
    version_of,
)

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
    card_type: str = ""
    """As the source calls it, such as "Event". Empty: not known."""
    first_priced_on: date | None = None
    """None: the prices do not reach back far enough to say it."""

    def is_out_for(self, time: timedelta, today: date) -> bool:
        since = out_since(self.released_on, self.first_priced_on)
        return since is not None and today - since >= time


@dataclass(frozen=True)
class Signal:
    key: Hashable
    score: float
    """0 to 100: the share of ranked cards of its market that stand lower."""
    parts: Mapping[Part, float]
    """Each from 0 to 100 among the same cards. 50 where it is not known."""
    unknown: tuple[Part, ...]
    characters: tuple[str, ...]
    """Everybody the card shows. The first is the one that most cards are of, and speaks for it in
    the parts below. Empty for a card that shows nobody known."""
    others: int
    """Cards of that character that count, without this one."""
    character_change: float | None
    """Of these others in 13 weeks, on average. 0.1 is 10% more."""
    comparable: Decimal | None
    """What cards like it cost. No forecast and no value."""
    peers: int
    jumped: bool


def rank(cards: Sequence[Listing], today: date) -> list[Signal]:
    """All cards of one market that can be ranked, the best first."""
    settled = [
        card
        for card in cards
        if card.price >= FOLLOWED
        and card.is_out_for(SETTLED, today)
        and oddity_of(card.name, card.set_name, card.rarity) is None
    ]
    shown = {card.key: characters_of(card.name, card.card_type) for card in settled}
    changes = _Others(
        (shown[card.key], log(card.price / card.quarter_ago))
        for card in settled
        if card.quarter_ago
    )
    compared = [card for card in settled if card.price >= COMPARED]
    breadth = Counter(name for card in compared for name in shown[card.key])
    usual = _usual_prices(compared)
    premiums = _Others((shown[card.key], log(card.price) - usual[card.key][0]) for card in compared)

    ranked = [card for card in compared if _can_be_ranked(card, today)]
    raw: dict[Part, list[float | None]] = {part: [] for part in PARTS}
    found = []
    for card in ranked:
        # The first one named wins a tie.
        widest = sorted(shown[card.key], key=lambda name: -breadth[name])
        shown[card.key] = tuple(widest)
        character = widest[0] if widest else None
        own_change = log(card.price / card.quarter_ago) if card.quarter_ago else None
        others, change = changes.without(character, own_change)
        middle, peers = usual[card.key]
        cards_of_it, premium = premiums.without(character, log(card.price) - middle)
        fair = middle + premium * cards_of_it / (cards_of_it + DRAWN_TO_ZERO)
        is_moving = others >= FEWEST_OTHERS
        is_comparable = peers >= FEWEST_PEERS or cards_of_it >= FEWEST_OTHERS
        raw["offers"].append(log(card.low / card.price) if card.low else None)
        others_of_it = breadth[character] - 1 if character else 0
        raw["breadth"].append(others_of_it if character else None)
        raw["character"].append(change if is_moving else None)
        raw["comparables"].append(fair - log(card.price) if is_comparable else None)
        found.append(
            (
                others_of_it,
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
            characters=shown[card.key],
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
        and card.is_out_for(OLD_ENOUGH, today)
        and card.low is not None
        and 0 < card.low <= card.price * NEAR
    )


class _Others:
    """The mean over the other cards of a character, so that no card speaks for itself."""

    def __init__(self, values: Iterable[tuple[Iterable[str], float]]) -> None:
        self._sum: dict[str, float] = defaultdict(float)
        self._count: dict[str, int] = defaultdict(int)
        for characters, value in values:
            for character in characters:
                self._sum[character] += value
                self._count[character] += 1

    def without(self, character: str | None, own: float | None) -> tuple[int, float]:
        """How many others there are, and their mean. `own` is None for one that is not in it."""
        if character is None:
            return 0, 0.0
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
