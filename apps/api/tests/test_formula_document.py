"""The score, calculated a second time from docs/research/MARKET_SCORING_FORMULAS.md (MF-02).

Written from that text. It shares with the application only how a name is read, which has a document
and tests of its own.
"""

import random
from collections.abc import Hashable
from datetime import date, timedelta
from decimal import Decimal
from math import log
from statistics import mean, median

import pytest

from gradeorsell.modules.intelligence.identity import characters_of, version_of
from gradeorsell.modules.intelligence.signals import Listing, rank

TODAY = date(2026, 6, 1)


@pytest.mark.parametrize("seed", range(8))
def test_the_document_alone_gives_the_same_score(seed: int) -> None:
    cards = invented(random.Random(seed))  # noqa: S311
    found = {signal.key: signal for signal in rank(cards, TODAY)}
    parts, scores = by_the_document(cards)
    assert set(found) == set(scores)
    assert 60 < len(scores) < len(cards) - 60
    for key, signal in found.items():
        assert dict(signal.parts) == pytest.approx(parts[key], abs=1e-6)
        assert signal.score == pytest.approx(scores[key], abs=1e-6)
    # Every part is known for some and not for others.
    for part in ("offers", "character", "comparables"):
        unknown = sum(part in signal.unknown for signal in found.values())
        assert 0 < unknown < len(found)


def invented(chance: random.Random) -> list[Listing]:
    def near(price: float, by: float) -> Decimal:
        return Decimal(str(round(price * chance.uniform(1 - by, 1 + by), 2)))

    cards = []
    for number in range(1000):
        price = round(chance.choice((4, 9, 15, 30, 60, 150, 1900)) * chance.uniform(0.8, 1.3), 2)
        # Eight characters with many cards and eight with few.
        name = f"Name{chance.choice((*range(8), *range(8), *range(8), *range(30)))}"
        version = chance.choice(("", "", " (Alternate Art)"))
        cards.append(
            Listing(
                key=number,
                name=f"{name}{version}",
                set_name=f"Set {chance.randrange(6)}",
                rarity=chance.choice(("Rare", "Rare", "Rare", "Common", "Gold")),
                finish="Foil",
                price=Decimal(str(price)),
                low=chance.choice((None, *(near(price, 0.15) for _ in range(9)))),
                released_on=TODAY - timedelta(days=chance.choice((30, 200, 500, 800, 900, 4000))),
                first_priced_on=chance.choice(
                    (None, None, TODAY - timedelta(days=chance.choice((40, 300, 700))))
                ),
                month_ago=chance.choice((None, *(near(price, 0.3) for _ in range(9)))),
                quarter_ago=chance.choice((None, *(near(price, 0.45) for _ in range(9)))),
                priced_on=TODAY - timedelta(days=chance.choice((0, 0, 0, 3, 4))),
                moved_on=TODAY - timedelta(days=chance.choice((0, 5, 55, 56))),
                second=chance.choice((None, None, near(price, 0.35))),
                weekly_lows=tuple(near(price * 0.8, 0.5) for _ in range(chance.choice((2, 3, 4)))),
            )
        )
    return cards


def by_the_document(
    cards: list[Listing],
) -> tuple[dict[Hashable, dict[str, float]], dict[Hashable, float]]:
    shown = {card.key: characters_of(card.name) for card in cards}
    kind = {
        card.key: (card.set_name, card.rarity, card.finish, version_of(card.name)) for card in cards
    }

    def days_out(card: Listing) -> int:
        assert card.released_on
        return (TODAY - max(card.released_on, card.first_priced_on or card.released_on)).days

    def is_settled(card: Listing) -> bool:
        assert card.priced_on
        assert card.moved_on
        return (
            card.price >= 5
            and days_out(card) >= 60
            and (TODAY - card.priced_on).days <= 3
            and (TODAY - card.moved_on).days < 56
        )

    def has_jumped(card: Listing) -> bool:
        return any(
            before is not None and card.price > before * times
            for before, times in (
                (card.month_ago, Decimal("1.25")),
                (card.quarter_ago, Decimal("1.5")),
            )
        )

    def is_ranked(card: Listing) -> bool:
        assert card.released_on
        is_confirmed = (
            card.released_on.year >= 2017
            if card.second is None
            else card.second * Decimal("0.75") <= card.price <= card.second * Decimal("1.25")
        )
        return (
            is_settled(card)
            and 20 <= card.price <= 2000
            and days_out(card) >= 365
            and card.month_ago is not None
            and is_confirmed
            and card.low is not None
            and card.low <= card.price * Decimal("1.1")
        )

    witnesses = [card for card in cards if is_settled(card) and not has_jumped(card)]
    compared = [card for card in witnesses if card.price >= 10]
    wide = [card for card in witnesses if min(card.price, card.quarter_ago or card.price) >= 10]

    def middle_of_kind(card: Listing) -> float | None:
        prices = [
            log(one.price)
            for one in compared
            if kind[one.key] == kind[card.key] and one.key != card.key
        ]
        return median(prices) if len(prices) >= 4 else None

    premium = {
        card.key: log(card.price) - middle
        for card in compared
        if (middle := middle_of_kind(card)) is not None
    }

    def measures(card: Listing) -> dict[str, float | None]:
        [character] = shown[card.key]
        others = [
            one for one in witnesses if one.key != card.key and shown[one.key] == (character,)
        ]
        found: dict[str, float | None] = {}
        assert card.month_ago
        price = max(card.price, card.month_ago)
        lows = sorted(card.weekly_lows)
        low = lows[(len(lows) - 1) // 2]
        found["offers"] = None if len(lows) < 3 or low < price / 2 else log(min(low, price) / price)
        found["breadth"] = len([one for one in wide if one in others])
        changes = [
            log(min(one.price, one.month_ago) / one.quarter_ago)
            for one in others
            if one.month_ago and one.quarter_ago
        ]
        found["character"] = median(changes) if len(changes) >= 5 else None
        middle = middle_of_kind(card)
        premiums = [premium[one.key] for one in others if one.key in premium]
        extra = median(premiums) * len(premiums) / (len(premiums) + 3) if premiums else 0
        found["comparables"] = (
            None
            if middle is None
            else middle + extra - log(max(price, card.quarter_ago or card.price))
        )
        return found

    of_cards = {card.key: measures(card) for card in cards if is_ranked(card)}
    parts: dict[Hashable, dict[str, float]] = {key: {} for key in of_cards}
    for part in ("offers", "breadth", "character", "comparables"):
        known = [value for one in of_cards.values() if (value := one[part]) is not None]
        for key, one in of_cards.items():
            value = one[part]
            parts[key][part] = 50.0 if value is None else place(value, known)
    means = {key: mean(one.values()) for key, one in parts.items()}
    return parts, {key: place(one, list(means.values())) for key, one in means.items()}


def place(value: float, known: list[float]) -> float:
    lower = sum(round(one, 9) < round(value, 9) for one in known)
    equal = sum(round(one, 9) == round(value, 9) for one in known)
    return (lower + (equal + 1) / 2) / len(known) * 100
