"""The score, the past results and the basket. All cards and prices are invented."""

import random
from collections.abc import Hashable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations
from typing import Any

import pytest

from gradeorsell.modules.intelligence import basket
from gradeorsell.modules.intelligence.basket import PROFILES, Candidate, Risk, choose
from gradeorsell.modules.intelligence.outlook import HORIZONS, MARKETS, Range, past_range
from gradeorsell.modules.intelligence.signals import (
    PARTS,
    Listing,
    Signal,
    _percentiles,
    rank,
)

TODAY = date(2026, 6, 1)
OLD = TODAY - timedelta(days=800)
D20, D40 = Decimal(20), Decimal(40)


def listing(name: str, price: str = "40", **changes: Any) -> Listing:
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
        priced_on=TODAY,
        moved_on=TODAY - timedelta(days=5),
        weekly_lows=(Decimal(price),) * 4,
    )
    return replace(card, **changes)


def by_name(cards: list[Listing]) -> dict[Hashable, Signal]:
    return {signal.key: signal for signal in rank(cards, TODAY)}


def test_a_card_near_its_usual_cheapest_offer_stands_higher() -> None:
    cards = [
        listing(f"Card {letter}", weekly_lows=(Decimal(low),) * 4)
        for letter, low in zip("ABCD", ("40", "35", "30", "25"), strict=True)
    ]
    assert [signal.key for signal in rank(cards, TODAY)] == [
        "Card A",
        "Card B",
        "Card C",
        "Card D",
    ]


def test_buying_the_cheapest_copy_changes_nothing_in_the_same_week() -> None:
    """MM-01: one offer less must not lift a card."""
    before = [listing(f"Card {n}", weekly_lows=(Decimal(20 + n),) * 4) for n in range(10)]
    after = [replace(before[0], low=Decimal(44), weekly_lows=(D20, D20, D20, Decimal(44)))]
    assert by_name(before)["Card 0"].score == by_name([*after, *before[1:]])["Card 0"].score


def test_an_offer_above_the_price_is_no_sign_of_scarcity() -> None:
    """MM-07: it counts like one at the price."""
    found = by_name(
        [listing("At", weekly_lows=(D40,) * 4), listing("Above", weekly_lows=(Decimal(44),) * 4)]
    )
    assert found["At"].parts["offers"] == found["Above"].parts["offers"]


@pytest.mark.parametrize("lows", [(), (D40, D40), (Decimal("0.01"),) * 4])
def test_offers_that_say_nothing_are_unknown(lows: tuple[Decimal, ...]) -> None:
    """MM-08: one absurd offer buries no card. And two weeks are too few to know what is usual."""
    others = [listing(f"Card {n}", weekly_lows=(Decimal(30 + n),) * 4) for n in range(3)]
    found = by_name([*others, listing("Odd", weekly_lows=lows)])["Odd"]
    assert "offers" in found.unknown
    assert found.parts["offers"] == 50


def test_a_character_is_followed_by_its_other_cards() -> None:
    rising = [listing(f"Riser ({n})", quarter_ago=Decimal(32)) for n in "abcde"]
    flat = [listing(f"Flat ({n})") for n in "abcdef"]
    found = by_name([*rising, listing("Riser (f)"), *flat])
    # Its own price stood still, and the five others rose by a quarter.
    assert found["Riser (f)"].character_change == pytest.approx(0.25)
    assert found["Riser (f)"].others == 5
    assert found["Flat (a)"].character_change == pytest.approx(0)
    assert found["Riser (f)"].parts["character"] > found["Flat (a)"].parts["character"]


def test_four_others_are_too_few_to_speak_for_a_character() -> None:
    found = by_name([listing(f"Riser ({n})", quarter_ago=Decimal(32)) for n in "abcde"])
    assert found["Riser (a)"].character_change is None
    assert "character" in found["Riser (a)"].unknown


@pytest.mark.parametrize("times", [2, 5, 100])
def test_one_odd_sale_of_another_card_moves_nothing(times: int) -> None:
    """MM-02 and MM-09: the card that jumped is no witness, whatever its price is now."""
    cards = [listing(f"Pumped ({n})", quarter_ago=D40, month_ago=D40) for n in "abcdefg"]
    quiet = [listing(f"Quiet ({n})", quarter_ago=Decimal(39)) for n in "abcdefg"]
    # Its price is within what can be ranked or not. Nothing of it may reach the others.
    odd = replace(cards[-1], price=D40 * times)
    before, after = by_name([*cards, *quiet]), by_name([*cards[:-1], odd, *quiet])
    assert after["Pumped (a)"].character_change == before["Pumped (a)"].character_change == 0
    assert after["Pumped (a)"].comparable == before["Pumped (a)"].comparable
    assert after["Pumped (a)"].score == pytest.approx(before["Pumped (a)"].score, abs=8)


def test_a_pump_of_all_others_is_no_trend() -> None:
    """MM-03: all of them jumped, so nobody is left to speak for the character."""
    pumped = [listing(f"Target ({n})", month_ago=Decimal(31)) for n in "abcdef"]
    found = by_name([listing("Target (x)"), *pumped])["Target (x)"]
    assert (found.character_change, found.others) == (None, 0)


def test_a_rise_that_is_too_small_for_a_jump_has_to_last_a_month() -> None:
    """MM-03: the attack rises by 24%, under the limit of a jump."""

    def change(month_ago: int) -> float | None:
        pumped = [
            listing(f"Target ({n})", "49.6", month_ago=Decimal(month_ago), quarter_ago=D40)
            for n in "abcdef"
        ]
        found = by_name([listing("Target (x)"), *pumped])["Target (x)"]
        assert found.others == 6
        return found.character_change

    assert change(40) == pytest.approx(0)
    # Who holds it for a month has shown a trend, or paid for one.
    assert change(48) == pytest.approx(0.2)


def test_a_character_is_judged_by_the_middle_of_its_cards() -> None:
    """MF-06: with an average, one card that lost much speaks for all."""
    others = [listing(f"Target ({n})") for n in "abcde"]
    fell = listing("Target (f)", "12", quarter_ago=D40)
    found = by_name([listing("Target (x)"), *others, fell])["Target (x)"]
    assert found.others == 6
    assert found.character_change == pytest.approx(0)


def test_differences_in_the_last_digit_are_none() -> None:
    """MF-03: two sums of the same numbers in another order."""
    first, second, lower = _percentiles([0.1 + 0.2, 0.3, 0.2])
    assert first == second > lower
    first, second = _percentiles([0.3, 0.300001])
    assert first < second


def test_a_card_lifted_for_a_week_does_not_make_a_character_popular() -> None:
    old = [listing(f"Known ({n})") for n in "abc"]
    new = [listing(f"Known ({n})", "10.01", quarter_ago=Decimal(8)) for n in "defg"]
    assert by_name([*old, *new])["Known (a)"].others == 2
    parts = by_name([*old, *new, *(listing(f"Other ({n})") for n in "abc")])
    assert parts["Known (a)"].parts["breadth"] == parts["Other (a)"].parts["breadth"]


def test_a_cheaper_card_than_its_peers_stands_higher() -> None:
    peers = [listing(f"Peer {letter}", "100") for letter in "ABCDE"]
    found = by_name([*peers, listing("Cheap", "50")])
    assert found["Cheap"].comparable == pytest.approx(Decimal(100))
    assert found["Cheap"].peers == 5
    assert found["Cheap"].parts["comparables"] > found["Peer A"].parts["comparables"]


def test_a_card_is_not_cheap_because_it_fell() -> None:
    """MM-11: a reprint takes 40% off, and must not lift the card."""
    peers = [listing(f"Peer {letter}", "100") for letter in "ABCDE"]
    whole = by_name([*peers, listing("Fell", "100")])["Fell"]
    fell = by_name([*peers, listing("Fell", "60", quarter_ago=Decimal(100))])["Fell"]
    assert fell.parts["comparables"] <= whole.parts["comparables"]
    assert (whole.fell, fell.fell) == (False, True)
    # Also when it was dear for a month only.
    back = listing("Fell", "60", month_ago=Decimal(100), quarter_ago=Decimal(60))
    assert by_name([*peers, back])["Fell"].parts["comparables"] <= whole.parts["comparables"]


def test_a_card_without_others_of_its_kind_has_no_comparison() -> None:
    """TC-05: it was compared with itself."""
    cards = [listing(f"Peer {letter}", "100") for letter in "ABCD"]
    assert by_name(cards)["Peer A"].comparable is None
    assert by_name(cards)["Peer A"].peers == 3


def test_a_part_that_is_not_known_is_neutral_and_named() -> None:
    alone = rank([listing("Alone")], TODAY)[0]
    assert set(alone.unknown) == {"character", "comparables"}
    assert alone.parts["character"] == alone.parts["comparables"] == 50
    assert set(alone.parts) == set(PARTS)


def test_the_order_of_the_rows_does_not_matter() -> None:
    """MF-03: sums of the same numbers can differ in their last digit."""
    chance = random.Random(3)  # noqa: S311
    cards = [
        listing(f"Name{n % 7} ({n})", str(30 + n % 11), quarter_ago=Decimal(29 + n % 5))
        for n in range(60)
    ]
    expected = {key: signal.score for key, signal in by_name(cards).items()}
    for _ in range(5):
        chance.shuffle(cards)
        assert {key: signal.score for key, signal in by_name(cards).items()} == expected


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
def test_cards_that_the_test_does_not_cover_are_left_out(changes: dict[str, Any]) -> None:
    assert rank([replace(listing("Card"), **changes)], TODAY) == []


@pytest.mark.parametrize(
    ("changes", "jumped", "fell"),
    [
        ({"month_ago": Decimal(30)}, True, False),
        ({"month_ago": Decimal(32)}, False, False),
        # MM-04: a rise of 32 days ago was forgotten.
        ({"quarter_ago": Decimal(26)}, True, False),
        ({"quarter_ago": Decimal(27)}, False, False),
        ({"month_ago": Decimal(58)}, False, True),
        ({"month_ago": Decimal(57)}, False, False),
        ({"quarter_ago": Decimal(67)}, False, True),
        ({"quarter_ago": Decimal(66)}, False, False),
        ({"quarter_ago": None}, False, False),
    ],
)
def test_a_jump_and_a_fall_are_marked(changes: dict[str, Any], jumped: bool, fell: bool) -> None:
    [found] = rank([listing("Card", **changes)], TODAY)
    assert (found.jumped, found.fell) == (jumped, fell)


def test_a_higher_band_never_had_a_worse_middle_after_a_year() -> None:
    for market in MARKETS:
        for horizon in HORIZONS:
            for score in (0, 55, 85, 95):
                found = past_range(market, horizon, score)
                assert found.low <= found.middle <= found.high
        middles = [past_range(market, 52, score).middle for score in (0, 50, 80)]
        assert middles == sorted(middles)


def candidate(key: int, cost: int, middle: int, **changes: Any) -> Candidate:
    net = Range(Decimal(-cost) / 10, Decimal(middle), Decimal(cost))
    card = Candidate(key, 95, Decimal(cost), net, (f"character {key}",), f"set {key}", "market", 4)
    return replace(card, **changes)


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
    one = [candidate(n, 40, 20, characters=("same",)) for n in range(5)]
    assert len(choose(one, Decimal(500), PROFILES["balanced"]).cards) == 1
    assert len(choose(one, Decimal(500), PROFILES["aggressive"]).cards) == 2
    one = [candidate(n, 40, 20, set_name="same") for n in range(5)]
    assert len(choose(one, Decimal(500), PROFILES["conservative"]).cards) == 2


def test_a_pair_counts_for_both_of_its_characters() -> None:
    """Asked for by the retest of TC-04: nobody noticed when only the first one counted."""
    cards = [
        candidate(1, 40, 20, characters=("eevee", "snorlax")),
        candidate(2, 40, 20, characters=("snorlax",)),
        candidate(3, 40, 20, characters=("eevee",)),
    ]
    chosen = choose(cards, Decimal(500), PROFILES["balanced"]).cards
    everybody = [name for card in chosen for name in card.characters]
    assert len(everybody) == len(set(everybody))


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
                characters=(chance.choice("abcdef"),),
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
