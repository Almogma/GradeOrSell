"""What somebody who knows the rules could do to the score, on a copy of the real market.

    cd apps/api
    uv run --with pandas,pyarrow python ../../scripts/research/attacks.py <directory>

The directory is the one of download.py. Each attack changes numbers in memory and nothing else, and
asks how many cards below 80 pass it. The audit found 33% for one bought offer (MM-01). The results
are in docs/research/v2/12_ADVERSARIAL_TEST_RESULTS.md.
"""

import random
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
from panel import MARKETS, Panel, listings, week_of

from gradeorsell.modules.intelligence.identity import characters_of
from gradeorsell.modules.intelligence.signals import Listing, Signal, left_out, rank

CARDS, HIGH, CENT = 60, 80, Decimal("0.01")
type Market = list[Listing]
type Attack = Callable[[Listing, Sequence[Listing], date], Sequence[Listing]]
"""What takes the place of the target and of the other cards of its character."""


def _offers(card: Listing, low: Decimal, weeks: int = 1) -> Listing:
    return replace(card, low=low, weekly_lows=card.weekly_lows[:-weeks] + (low,) * weeks)


def _times(card: Listing, factor: str, today: date) -> Listing:
    return replace(card, price=(card.price * Decimal(factor)).quantize(CENT), moved_on=today)


def _cheapest(others: Sequence[Listing], factor: str, today: date) -> list[Listing]:
    return [_times(min(others, key=lambda card: card.price), factor, today)] if others else []


def _reprint(card: Listing, today: date) -> Listing:
    low = (card.low or card.price) * Decimal("0.6")
    return _offers(_times(card, "0.6", today), low)


ATTACKS: dict[str, Attack] = {
    "MM-01 cheapest offer bought": lambda card, _, __: [_offers(card, card.price)],
    "MM-01 and again next week": lambda card, _, __: [_offers(card, card.price, 2)],
    "MM-07 offer 9% above the price": lambda card, _, __: [
        _offers(card, card.price * Decimal("1.09"))
    ],
    "MM-08 offer of a cent": lambda card, _, __: [_offers(card, CENT)],
    "MM-02 another card x2": lambda _, others, today: _cheapest(others, "2", today),
    "MM-09 another card x100": lambda _, others, today: _cheapest(others, "100", today),
    "MM-03 all others +24%": lambda _, others, today: [_times(x, "1.24", today) for x in others],
    "MM-06 offer bought, another x3": lambda card, others, today: [
        _offers(card, card.price),
        *_cheapest(others, "3", today),
    ],
    "MM-11 own price -40%": lambda card, _, today: [_reprint(card, today)],
}


def _attacked(task: tuple[str, str, Market, date]) -> list[tuple[str, str, float, float | None]]:
    market, name, cards, today = task
    before: dict[object, Signal] = {signal.key: signal for signal in rank(cards, today)}
    low = [key for key, one in before.items() if one.score < HIGH and not (one.jumped or one.fell)]
    found = []
    for key in random.Random(11).sample(low, min(CARDS, len(low))):  # noqa: S311
        card = next(one for one in cards if one.key == key)
        whom = before[key].characters[:1]
        others = [
            one
            for one in cards
            if one.key != key and set(whom) & set(characters_of(one.name, one.card_type))
        ]
        changed = {one.key: one for one in ATTACKS[name](card, others, today)}
        after = {
            signal.key: signal for signal in rank([changed.get(x.key, x) for x in cards], today)
        }.get(key)
        is_open = after is not None and not (after.jumped or after.fell)
        found.append((market, name, before[key].score, after.score if after and is_open else None))
    return found


def main(directory: Path) -> None:
    panel = Panel(directory)
    today = panel.days[-1].date()
    frame = week_of(panel, len(panel.days) - 1)
    markets = {MARKETS[cat]: listings(part, today) for cat, part in frame.groupby("cat")}
    for market, cards in markets.items():
        reasons = Counter(left_out(card, today) for card in cards)
        print(f"{market}: {reasons.pop(None)} of {len(cards)} ranked. Left out: {dict(reasons)}")
    tasks = [
        (market, name, cards, today) for name in ATTACKS for market, cards in markets.items()
    ]
    with ProcessPoolExecutor() as pool:
        rows = [row for part in pool.map(_attacked, tasks) for row in part]
    table = pd.DataFrame(rows, columns=["market", "attack", "before", "after"])
    table["move"] = table.after - table.before
    groups = table.groupby(["attack", "market"], sort=False)
    print(
        groups.agg(
            cards=("before", "size"),
            withheld=("after", lambda after: after.isna().sum()),
            middle=("move", "median"),
            most=("move", "max"),
            passed=("after", lambda after: (after >= HIGH).mean()),
        )
        .round(2)
        .to_string()
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
