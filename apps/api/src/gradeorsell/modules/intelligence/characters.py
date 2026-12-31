"""Which characters people buy, by the counted sales of their graded cards. Pure functions."""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from gradeorsell.modules.buying.demand import Demand, change_against
from gradeorsell.modules.intelligence.identity import shown_on

FEWEST_CARDS = 3
"""One card can be wanted for its own sake. From three on, it is about the character."""

type Character = tuple[str, str]
"""The game, and the name to compare by."""


@dataclass(frozen=True)
class Card:
    game: str
    name: str
    demand: Demand
    card_type: str = ""


@dataclass(frozen=True)
class Following:
    character: Character
    name: str
    cards: int
    """Whose sales are known. It has more."""
    demand: Demand
    change: float | None
    """Of the sales, against those of all known cards of the game."""


def followings(cards: Iterable[Card]) -> Mapping[Character, Following]:
    of: dict[Character, list[Card]] = defaultdict(list)
    markets: dict[str, list[Demand]] = defaultdict(list)
    names: dict[Character, Counter[str]] = defaultdict(Counter)
    for card in cards:
        for name in shown_on(card.name, card.card_type):
            character = card.game, name.casefold()
            of[character].append(card)
            names[character][name] += 1
        markets[card.game].append(card.demand)
    whole = {game: Demand.of(demands) for game, demands in markets.items()}
    found = {}
    for character, its_cards in of.items():
        if len(its_cards) < FEWEST_CARDS:
            continue
        demand = Demand.of(card.demand for card in its_cards)
        found[character] = Following(
            character=character,
            name=names[character].most_common(1)[0][0],
            cards=len(its_cards),
            demand=demand,
            change=change_against(demand, whole[character[0]]),
        )
    return found
