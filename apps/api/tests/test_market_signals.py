"""The score, the past results and the basket. All cards and prices are invented."""

import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations

import pytest

from gradeorsell.modules.intelligence import basket
from gradeorsell.modules.intelligence.basket import PROFILES, Candidate, Risk, choose
from gradeorsell.modules.intelligence.outlook import HORIZONS, MARKETS, Range, past_range
from gradeorsell.modules.intelligence.signals import (
    PARTS,
    Listing,
    character_of,
    rank,
    version_of,
)

TODAY = date(2026, 6, 1)
OLD = TODAY - timedelta(days=800)


def listing(name: str, price: str = "40", **changes: object) -> Listing:
    card = Listing(
        key=name,
        name=name,
        set_name="Test Set",
        rarity="Rare",
        finish="Foil",
        price=Decimal(price),
        low=Decimal(price),
        released_on=OLD,
        month_ago=Decimal(price),
        quarter_ago=Decimal(price),
    )
    return replace(card, **changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("name", "character", "version"),
    [
        ("Testachu ex - 203/193", "testachu", ""),
        ("Testachu VMAX (Alternate Art Secret)", "testachu", "alternate art secret"),
        ("Dark Testachu", "testachu", ""),
        ("Captain.D.Test (016) (Parallel)", "captain.d.test", "parallel"),
        ("Captain.D.Test (016)", "captain.d.test", ""),
        # A hyphen inside a name is part of it.
        ("Test-Oh", "test-oh", ""),
    ],
)
def test_the_character_is_read_from_the_name(name: str, character: str, version: str) -> None:
    assert (character_of(name), version_of(name)) == (character, version)


def test_a_card_near_its_cheapest_offer_stands_higher() -> None:
    cards = [
        listing(f"Card {letter}", low=Decimal(low))
        for letter, low in zip("ABCD", ("40", "30", "20", "10"), strict=True)
    ]
    assert [signal.key for signal in rank(cards, TODAY)] == [
        "Card A",
        "Card B",
        "Card C",
        "Card D",
    ]


def test_a_character_is_followed_by_its_other_cards() -> None:
    rising = [listing(f"Riser ({n})", quarter_ago=Decimal(20)) for n in ("a", "b", "c")]
    late = listing("Riser (d)")
    flat = [listing(f"Flat ({n})") for n in ("a", "b", "c", "d")]
    found = {signal.key: signal for signal in rank([*rising, late, *flat], TODAY)}
    # Its own price stood still, and the three others doubled.
    assert found["Riser (d)"].character_change == pytest.approx(1)
    assert found["Riser (d)"].others == 3
    assert found["Flat (a)"].character_change == pytest.approx(0)
    assert found["Riser (d)"].score > found["Flat (a)"].score


def test_a_cheaper_card_than_its_peers_stands_higher() -> None:
    peers = [listing(f"Peer {letter}", "100") for letter in "ABCD"]
    cheap = listing("Cheap", "50")
    found = {signal.key: signal for signal in rank([*peers, cheap], TODAY)}
    assert found["Cheap"].comparable == pytest.approx(Decimal(100))
    assert found["Cheap"].parts["comparables"] > found["Peer A"].parts["comparables"]


def test_a_part_that_is_not_known_is_neutral_and_named() -> None:
    alone = rank([listing("Alone")], TODAY)[0]
    assert set(alone.unknown) == {"character", "comparables"}
    assert alone.parts["character"] == alone.parts["comparables"] == 50
    assert set(alone.parts) == set(PARTS)


@pytest.mark.parametrize(
    "changes",
    [
        {"released_on": TODAY - timedelta(days=364)},
        {"released_on": None},
        {"low": None},
        {"low": Decimal(45)},
        {"price": Decimal("19.99")},
        {"price": Decimal("2000.01")},
    ],
)
def test_cards_that_the_test_does_not_cover_are_left_out(changes: dict[str, object]) -> None:
    assert rank([replace(listing("Card"), **changes)], TODAY) == []  # type: ignore[arg-type]


def test_a_jump_is_marked() -> None:
    found = rank([listing("Card", month_ago=Decimal(30))], TODAY)
    assert found[0].jumped
    assert not rank([listing("Card", month_ago=Decimal(32))], TODAY)[0].jumped


def test_a_higher_band_never_had_a_worse_middle_after_a_year() -> None:
    for market in MARKETS:
        for horizon in HORIZONS:
            for score in (0, 55, 85, 95):
                found = past_range(market, horizon, score)
                assert found.low <= found.middle <= found.high
        middles = [past_range(market, 52, score).middle for score in (0, 50, 80)]
        assert middles == sorted(middles)


def candidate(key: int, cost: int, middle: int, **changes: object) -> Candidate:
    net = Range(Decimal(-cost) / 10, Decimal(middle), Decimal(cost))
    card = Candidate(key, 95, Decimal(cost), net, f"character {key}", f"set {key}", "market", 4)
    return replace(card, **changes)  # type: ignore[arg-type]


def test_nothing_is_bought_when_nothing_pays() -> None:
    found = choose([candidate(1, 50, -5)], Decimal(500), PROFILES["aggressive"])
    assert found.cards == ()
    assert (found.cost, found.left) == (Decimal(0), Decimal(500))


def test_a_weak_card_or_one_with_few_facts_is_no_filler() -> None:
    cards = [candidate(1, 50, 20, score=79), candidate(2, 50, 20, known_parts=2)]
    for risk in PROFILES:
        assert choose(cards, Decimal(500), PROFILES[risk]).cards == ()


def test_the_budget_goes_to_several_cards() -> None:
    cards = [candidate(1, 500, 200), *(candidate(n, 100, 40) for n in range(2, 9))]
    found = choose(cards, Decimal(500), PROFILES["balanced"])
    assert len(found.cards) == 3  # 70% of the budget for one market.
    assert found.cost + found.left == 500


def test_a_small_budget_can_buy_one_card() -> None:
    found = choose([candidate(1, 50, 20)], Decimal(50), PROFILES["conservative"])
    assert [card.key for card in found.cards] == [1]


def test_a_character_and_a_set_are_limited() -> None:
    one = [candidate(n, 40, 20, character="same") for n in range(5)]
    assert len(choose(one, Decimal(500), PROFILES["balanced"]).cards) == 1
    assert len(choose(one, Decimal(500), PROFILES["aggressive"]).cards) == 2
    one = [candidate(n, 40, 20, set_name="same") for n in range(5)]
    assert len(choose(one, Decimal(500), PROFILES["conservative"]).cards) == 2


@pytest.mark.parametrize("risk", PROFILES)
def test_it_comes_near_the_best_of_all_baskets(risk: Risk) -> None:
    chance = random.Random(5)  # noqa: S311
    profile, budget, reached = PROFILES[risk], Decimal(300), []
    for _ in range(25):
        cards = [
            candidate(
                key,
                cost := chance.randint(25, 140),
                chance.randint(cost // 8, cost // 2),
                score=chance.uniform(90, 100),
                character=chance.choice("abcdef"),
                set_name=chance.choice("vwxyz"),
                market=chance.choice("123"),
            )
            for key in range(11)
        ]
        found = choose(cards, budget, profile)
        assert basket._fits(found.cards, budget, profile)
        every = [
            basket._total(some, profile)
            for count in range(1, 9)
            for some in combinations([c for c in cards if basket.is_worth(c, profile)], count)
            if basket._fits(some, budget, profile)
        ]
        best = max(every, default=Decimal(0))
        reached.append(float(basket._total(found.cards, profile) / best) if best else 1.0)
    assert min(reached) > 0.85
    assert sum(reached) / len(reached) > 0.98
