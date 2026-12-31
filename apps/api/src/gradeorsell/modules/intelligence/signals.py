"""How a raw card stands among the cards of its market, by signals that held on past prices.

Pure functions. What each part means, how it was tested and what failed the test is in
docs/research/MARKET_SCORING_FORMULAS.md. `scripts/research/backtest.py` runs this very code on past
weeks, so what was tested is what is shown.
"""

from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from math import exp, log
from statistics import fmean, median, median_low
from typing import Literal

from gradeorsell.modules.intelligence.identity import (
    Oddity,
    characters_of,
    oddity_of,
    out_since,
    version_of,
)
from gradeorsell.modules.intelligence.integrity import (
    CURRENCY,
    Fault,
    fault_of,
    price_fault,
)

METHOD = 2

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
JUMP, LONG_JUMP = Decimal("0.25"), Decimal("0.5")
"""In 30 and in 91 days. Cards did worse after it than others of the same market."""
FALL, LONG_FALL = Decimal("0.3"), Decimal("0.4")
"""In 30 and in 91 days. A reprint, a correction or a ban looks like this, and nothing here can tell
which it was."""
TOO_CHEAP = Decimal("0.5")
"""An offer below this part of the price is a damaged copy or a mistake, and says nothing."""
OFFER_WEEKS = 4
FEWEST_OFFERS = 3
"""Weeks of the last four with an offer, so that nobody changes their middle within a day."""
FEWEST_PEERS = 4
"""Other cards of the same rarity in the set, from which on their middle price says something."""
FEWEST_OTHERS = 5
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
    priced_on: date | None = None
    moved_on: date | None = None
    currency: str = CURRENCY
    second: Decimal | None = None
    weekly_lows: tuple[Decimal, ...] = ()
    """The cheapest offers of the last weeks, at most four, the newest last."""

    def is_out_for(self, time: timedelta, today: date) -> bool:
        since = out_since(self.released_on, self.first_priced_on)
        return since is not None and today - since >= time

    @property
    def usual_low(self) -> Decimal | None:
        """The middle of the last weekly offers, the lower one of two. Buying the cheapest copy
        moves it at most to the next one of the offers of the weeks before."""
        lows = self.weekly_lows[-OFFER_WEEKS:]
        return median_low(lows) if len(lows) >= FEWEST_OFFERS else None

    @property
    def jumped(self) -> bool:
        return _rose(self.price, self.month_ago, JUMP) or _rose(
            self.price, self.quarter_ago, LONG_JUMP
        )

    @property
    def fell(self) -> bool:
        return _rose(self.price, self.month_ago, -FALL) or _rose(
            self.price, self.quarter_ago, -LONG_FALL
        )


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
    """Other cards of its rarity in its set."""
    jumped: bool
    fell: bool


def _rose(price: Decimal, before: Decimal | None, part: Decimal) -> bool:
    """By more than the part. A negative one asks for a fall of at least so much."""
    if before is None:
        return False
    return price > before * (1 + part) if part > 0 else price <= before * (1 + part)


Reason = Fault | Oddity | Literal["price", "young", "no_offer"]
"""Why a card is not ranked."""


def left_out(card: Listing, today: date) -> Reason | None:
    """The first reason not to rank a card. None: it is ranked."""
    if not RANKED <= card.price <= RANKED_TO:
        return "price"
    if oddity := oddity_of(card.name, card.set_name, card.rarity):
        return oddity
    if not card.is_out_for(OLD_ENOUGH, today):
        return "young"
    if fault := fault_of(card, today):
        return fault
    if card.low is None or not 0 < card.low <= card.price * NEAR:
        return "no_offer"
    return None


def rank(cards: Sequence[Listing], today: date) -> list[Signal]:
    """All cards of one market that can be ranked, the best first."""
    settled = [
        card
        for card in cards
        if card.price >= FOLLOWED
        and card.is_out_for(SETTLED, today)
        and oddity_of(card.name, card.set_name, card.rarity) is None
        and price_fault(card, today) is None
    ]
    shown = {card.key: characters_of(card.name, card.card_type) for card in settled}
    # A card that just jumped is no witness for others: that is how a mistake or a pump spreads.
    witnesses = [card for card in settled if not card.jumped]
    changes = _Others(
        (card.key, shown[card.key], change)
        for card in witnesses
        if (change := _held_change(card)) is not None
    )
    breadth = Counter(name for card in witnesses if _was_worth(card) for name in shown[card.key])
    compared = [card for card in witnesses if card.price >= COMPARED]
    peers_of = _Peers(compared)
    premiums = _Others(
        (card.key, shown[card.key], log(card.price) - middle)
        for card in compared
        if (middle := peers_of.middle(card)[0]) is not None
    )

    ranked = [card for card in settled if left_out(card, today) is None]
    raw: dict[Part, list[float | None]] = {part: [] for part in PARTS}
    found = []
    for card in ranked:
        # The first one named wins a tie.
        widest = sorted(shown[card.key], key=lambda name: -breadth[name])
        shown[card.key] = tuple(widest)
        character = widest[0] if widest else None
        others, change = changes.without(character, card.key)
        middle, peers = peers_of.middle(card)
        cards_of_it, premium = premiums.without(character, card.key)
        drawn = (premium or 0.0) * cards_of_it / (cards_of_it + DRAWN_TO_ZERO)
        fair = None if middle is None else middle + drawn
        is_counted = card.price >= COMPARED and not card.jumped and _was_worth(card)
        others_of_it = breadth[character] - is_counted if character else 0
        known_change = change if others >= FEWEST_OTHERS else None
        raw["offers"].append(_offer(card))
        raw["breadth"].append(others_of_it if character else None)
        raw["character"].append(known_change)
        # A card that fell is not cheap because it fell.
        own = log(max(card.price, card.month_ago or card.price, card.quarter_ago or card.price))
        raw["comparables"].append(None if fair is None else fair - own)
        found.append(
            (
                others_of_it,
                None if known_change is None else exp(known_change) - 1,
                None if fair is None else Decimal(exp(fair)),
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
            jumped=card.jumped,
            fell=card.fell,
        )
        for index, (card, (others, change, fair_price, peers)) in enumerate(
            zip(ranked, found, strict=True)
        )
    ]
    return sorted(signals, key=lambda signal: signal.score, reverse=True)


def _held_change(card: Listing) -> float | None:
    """In 13 weeks. A rise counts as far as it was there a month ago too, and a fall counts at
    once: a real trend is still there next month, and a pump has to be paid for until then."""
    if not card.quarter_ago or not card.month_ago:
        return None
    return log(min(card.price, card.month_ago) / card.quarter_ago)


def _was_worth(card: Listing) -> bool:
    """Now and 13 weeks ago, so that lifting a card over the limit for a week does nothing."""
    return min(card.price, card.quarter_ago or card.price) >= COMPARED


def _offer(card: Listing) -> float | None:
    """How near the usual cheapest offer is to the price. None: not known, or not to be believed.

    An offer above the price is no better than one at the price. A price that just fell leaves the
    offers of the weeks before above it, so they are held against the price of then.
    """
    low = card.usual_low
    price = max(card.price, card.month_ago or card.price)
    if low is None or low < price * TOO_CHEAP:
        return None
    return log(min(low, price) / price)


class _Others:
    """The middle over the other cards of a character. No card speaks for itself, and one that
    moved out of proportion moves it no more than any other."""

    def __init__(self, values: Iterable[tuple[Hashable, Iterable[str], float]]) -> None:
        self._values: dict[str, dict[Hashable, float]] = defaultdict(dict)
        for key, characters, value in values:
            for character in characters:
                self._values[character][key] = value

    def without(self, character: str | None, own: Hashable) -> tuple[int, float | None]:
        """How many others there are, and their middle."""
        values = self._values.get(character or "", {})
        others = [value for key, value in values.items() if key != own]
        return len(others), median(others) if others else None


class _Peers:
    """The other cards of the same rarity, finish and version in the same set."""

    def __init__(self, cards: Iterable[Listing]) -> None:
        self._prices: dict[Hashable, dict[Hashable, float]] = defaultdict(dict)
        for card in cards:
            self._prices[self._kind(card)][card.key] = log(card.price)

    @staticmethod
    def _kind(card: Listing) -> Hashable:
        return card.set_name, card.rarity, card.finish, version_of(card.name)

    def middle(self, card: Listing) -> tuple[float | None, int]:
        """The logarithm of their middle price, and how many they are. None: too few to say it."""
        prices = [
            price
            for key, price in self._prices.get(self._kind(card), {}).items()
            if key != card.key
        ]
        return (median(prices) if len(prices) >= FEWEST_PEERS else None), len(prices)


def _percentiles(values: Sequence[float | None]) -> list[float]:
    """The place of each among those that are known, from 0 to 100. Equal ones share a place."""
    # Equal numbers can differ in the last digit, by the order in which they were added.
    values = [None if value is None else round(value, 9) for value in values]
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
