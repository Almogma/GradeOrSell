"""What became of the price of PSA 10 copies that somebody held? One question to a random sample.

    python3 scripts/research/held_tens.py <file>

Each line of the file is one printing in JSON: `game`, `released` as a date, and `points`, the
weekly history of its PSA 10 as [day, value in dollars, completed sales of that week]. Where it
comes from and what it says is in docs/research/BUYING_GRADED.md. The data is not in the repository.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import quantiles
from typing import Any

PERIODS = (("2026-06-24", "2026-09-23"), ("2026-09-23", "2026-12-23"), ("2026-06-24", "2026-12-23"))
LEAST_VALUE = 30
"""In dollars, at the start. Below it nearly nobody buys a graded copy to keep its value."""
WEEKS, LEAST_SALES = 6, 3
"""A value counts only when this many sales are behind it. Otherwise it is an old one."""

Card = dict[str, Any]


def value(card: Card, day: str) -> float | None:
    before = [point for point in card["points"] if point[0] <= day]
    sales = sum(point[2] or 0 for point in before[-WEEKS:])
    return before[-1][1] if sales >= LEAST_SALES else None


def changes(cards: list[Card], start: str, end: str) -> list[float]:
    found = []
    for card in cards:
        first, last = value(card, start), value(card, end)
        if first and last and first >= LEAST_VALUE:
            found.append(last / first - 1)
    return found


def main(path: Path) -> None:
    cards = [json.loads(line) for line in path.read_text().splitlines()]
    print(len(cards), "printings")
    groups: dict[str, Callable[[Card], bool]] = {
        "all": lambda card: True,
        "One Piece": lambda card: card["game"] == "one-piece",
        "Pokémon": lambda card: card["game"] == "pokemon",
        "out for a year": lambda card: bool(card["released"]) and card["released"] < "2025-06-24",
        "newer": lambda card: bool(card["released"]) and card["released"] >= "2025-06-24",
    }
    for name, belongs in groups.items():
        for start, end in PERIODS:
            found = changes([card for card in cards if belongs(card)], start, end)
            if len(found) < 10:
                continue
            low, middle, high = quantiles(found, n=4)
            fell = sum(change < 0 for change in found) / len(found)
            print(
                f"{name:15} {start} to {end}: {len(found):3} cards, middle {middle:+.0%},"
                f" half between {low:+.0%} and {high:+.0%}, {fell:.0%} fell"
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
