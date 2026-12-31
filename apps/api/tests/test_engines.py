"""The four engines, the gates and the budget. All cards and prices are invented."""

import random
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Any

import pytest

from gradeorsell.modules.buying.rules import Card, Price, Terms
from gradeorsell.modules.buying.service import STANDARD
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.worth import SHARE_OF_RATE, Graded
from gradeorsell.modules.intelligence import registry
from gradeorsell.modules.intelligence.budget import SMALL, USUAL, Choice, fill
from gradeorsell.modules.intelligence.gates import (
    GATES,
    Gate,
    Known,
    Reason,
    Status,
    confidence_of,
    for_grading,
    judge,
    scores,
    status_of,
)
from gradeorsell.modules.intelligence.grading_range import (
    CAREFUL,
    REJECTED,
    Question,
    grading_range,
    shares_of,
)
from gradeorsell.modules.intelligence.heat import (
    Moved,
    State,
    by_character,
    heats,
    pulse,
    state_of,
)
from gradeorsell.modules.intelligence.places import places_of
from gradeorsell.modules.intelligence.trading import POSTAGE, Route
from gradeorsell.modules.intelligence.undervalued import deal
from gradeorsell.modules.intelligence.valuation import Valuation, Value
from gradeorsell.modules.submissions.own_share import WEIGHT, OwnShare, own_share

TODAY = date(2026, 12, 31)
D = Decimal
TERMS = Terms(shipping=D(5), tax_rate=D("0.18"), tax_from=D(75))
COSTS = Costs(grading=D(40), selling_rate=D("0.1325"), selling_fixed=D("0.4"))
ROUTE = Route.of(TERMS, COSTS)
VALUE = Value(
    amount=D(60),
    low=D(50),
    high=D(70),
    basis="near_mint",
    sales=20,
    since=TODAY - timedelta(days=80),
    last_sold_on=TODAY - timedelta(days=2),
    until=TODAY - timedelta(days=2),
    confidence="medium",
)


# --- What a purchase costs and a sale leaves ---


def test_a_sale_pays_the_postage_to_the_buyer() -> None:
    """GE-02 and PM-04: the usual costs of a sale know of no stamp."""
    assert ROUTE.costs.selling_fixed == D("0.4") + POSTAGE
    own = Route.of(TERMS, replace(COSTS, selling_fixed=D(6)))
    assert own.costs.selling_fixed == 6
    assert ROUTE.resale(D(100)) == D("86.75") - D("5.4")
    assert ROUTE.resale(D(1)) == 0
    # From $75 on, the whole parcel is taxed.
    assert (ROUTE.acquisition(D(70)), ROUTE.acquisition(D(71))) == (D(75), D(76) * D("1.18"))


@pytest.mark.parametrize("price", [20, 40, 70, 100, 500])
def test_buying_and_selling_at_one_price_always_loses(price: int) -> None:
    assert D("0.15") < ROUTE.round_trip(D(price)) < D("0.55")


# --- Undervalued ---


def test_a_deal_is_held_against_the_low_end_of_the_value() -> None:
    found = deal(VALUE, D(38), ROUTE)
    assert found
    assert found.cost == 43
    assert found.resale == D(50) * D("0.8675") - D("5.4")
    assert found.gap == found.resale - 43 < 0 < found.usual_gap
    assert found.margin == found.gap / 43
    assert found.usual_gap == D(60) * D("0.8675") - D("5.4") - 43
    assert not found.pays
    cheaper = deal(VALUE, D(36), ROUTE)
    assert cheaper
    assert cheaper.usual_gap - found.usual_gap == 2
    # At 59% of what others paid it is no bargain but something else.
    trap = deal(VALUE, D("35.9"), ROUTE)
    assert trap
    assert trap.is_too_cheap
    # Also when it would bring a gain: that is what makes it a trap.
    trap = deal(VALUE, D(25), ROUTE)
    assert trap
    assert trap.gap > 0
    assert not trap.pays


def test_there_is_no_deal_without_a_value_or_an_offer() -> None:
    assert deal(None, D(1), ROUTE) is None
    assert deal(VALUE, None, ROUTE) is None
    assert deal(VALUE, D(0), ROUTE) is None


# --- Grading ---

CARD = Card(
    price=D(30),
    ten=Price(D(300), 12, is_sure=True),
    nine=Price(D(60), 8, is_sure=True),
    graded=Graded(ten=400, nine=400, total=1000),
    growth=D(0),
    released_on=date(2022, 1, 1),
)
NOBODY = own_share([])
QUESTION = Question(
    card=CARD,
    ten_range=(D(250), D(350)),
    costs=ROUTE.costs,
    fee=D(32),
    upcharge=lambda _: D(0),
    terms=TERMS,
    own=NOBODY,
)


def test_the_average_counts_every_grade_and_the_rejected() -> None:
    """By hand, for the usual case: 24% tens, 3% without a grade."""
    found = grading_range(QUESTION)
    assert found
    rate, fixed = D("0.8675"), D("5.4")
    nine = D("0.76") * D(400) / D(600)
    lower = D(1) - D("0.24") - nine
    paid = D(30) + 5 + 40
    left = [D(300) * rate - fixed, D(60) * rate - fixed, D(15) * rate - fixed]
    graded = D("0.24") * left[0] + nine * left[1] + lower * left[2]
    expected = D("0.97") * graded + D("0.03") * left[2] - paid
    assert found.usual.average == pytest.approx(expected)
    assert (found.usual.paid, found.usual.chance) == (D(75), D("0.24") * D("0.97"))
    assert found.usual.worst == pytest.approx(left[2] - paid)
    assert found.limit == D("0.4")


def test_the_cases_are_in_order_and_no_change_helps() -> None:
    found = grading_range(QUESTION)
    assert found
    assert found.careful.average < found.usual.average < found.hopeful.average
    assert found.careful.chance == D("0.4") * CAREFUL * (1 - REJECTED["careful"])
    # The careful case also sells the 10 at the low end.
    assert [case.ten for case in (found.careful, found.usual, found.hopeful)] == [
        D(250),
        D(300),
        D(350),
    ]
    assert all(average < found.usual.average for _, average in found.sensitivity)
    assert len(found.sensitivity) == 5
    small = dict(found.sensitivity)["small_parcel"]
    # Four times the way for a quarter of the cards: 8 dollars become 32.
    assert found.usual.average - small == pytest.approx(D(24))


def test_each_change_costs_what_it_says() -> None:
    found = grading_range(QUESTION)
    assert found
    lost = {name: found.usual.average - average for name, average in found.sensitivity}
    sold, rate = D("0.97"), D("0.8675")
    # A 10 falls by 40%, which 24% of the graded copies feel.
    assert lost["ten_falls"] == pytest.approx(sold * D("0.24") * D(300) * D("0.4") * rate)
    # The tax is on the fee and on the way: all that the parcel is worth in work.
    assert lost["tax_on_return"] == pytest.approx(D(40) * D("0.18"))
    nine = D("0.76") * D(400) / D(600)
    assert lost["nine_is_raw"] == pytest.approx(sold * nine * (D(60) - D(30)) * rate)


def test_the_careful_case_sells_a_nine_like_a_raw_card() -> None:
    """R4-05: a card whose nines carry it. It paid $29 with the careful assumptions."""
    card = replace(
        CARD,
        price=D(60),
        ten=Price(D(210), 20, is_sure=True),
        nine=Price(D(185), 20, is_sure=True),
        graded=Graded(300, 650, 1000),
    )
    found = grading_range(replace(QUESTION, card=card, ten_range=(D(200), D(220))))
    assert found
    assert found.careful.average < 0 < found.usual.average
    assert found.verdict == "depends"
    # One that sells for less than the raw card stays there.
    cheap = replace(card, nine=Price(D(40), 20, is_sure=True))
    lower = grading_range(replace(QUESTION, card=cheap, ten_range=(D(200), D(220))))
    assert lower
    assert lower.careful.average < found.careful.average
    assert dict(lower.sensitivity)["nine_is_raw"] == lower.usual.average


def test_it_depends_as_soon_as_the_hopeful_case_wins() -> None:
    card = replace(CARD, ten=Price(D(230), 12, is_sure=True))
    found = grading_range(replace(QUESTION, card=card, ten_range=(D(200), D(320))))
    assert found
    assert found.careful.average < found.usual.average < 0 < found.hopeful.average
    assert found.verdict == "depends"
    assert scores(replace(SOUND, grading=found))["grading_economics"] == "medium"


def test_the_worst_copy_brings_half_of_a_raw_one() -> None:
    """Without a grade or with a low one, and after everything that was paid."""
    dear = replace(QUESTION, upcharge=lambda value: D(100) if value > 10 else D(0))
    for question in (QUESTION, dear):
        found = grading_range(question)
        assert found
        left_over = D(15) * D("0.8675") - D("5.4") - question.upcharge(D(15))
        assert found.usual.worst == pytest.approx(left_over - found.usual.paid)


@pytest.mark.parametrize(("ten", "verdict"), [(1000, "pays"), (300, "depends"), (120, "loses")])
def test_it_pays_only_with_the_careful_assumptions(ten: int, verdict: str) -> None:
    price, spread = D(ten), (D(ten) * D("0.8"), D(ten) * D("1.2"))
    card = replace(CARD, ten=Price(price, 12, is_sure=True))
    found = grading_range(replace(QUESTION, card=card, ten_range=spread))
    assert found
    assert found.verdict == verdict


def test_the_needed_chance_wins_nothing() -> None:
    found = grading_range(QUESTION)
    assert found
    assert found.needed
    share = found.needed / (1 - REJECTED["usual"]) / D("0.4")
    exact = replace(QUESTION, own=OwnShare(20, 0, 9, D(9), share))
    at_it = grading_range(exact)
    assert at_it
    assert abs(at_it.usual.average) < D("0.000001")
    hopeless = replace(CARD, ten=Price(D(50), 9, is_sure=True), nine=None)
    never = grading_range(replace(QUESTION, card=hopeless, ten_range=(D(50), D(50))))
    assert never
    assert never.needed is None


def test_own_results_replace_the_assumption_and_narrow_the_range() -> None:
    assert shares_of(NOBODY) == (D("0.4"), D("0.6"), D("0.8"))
    few, many = (OwnShare(n, 0, n // 2, D(n), D("0.5")) for n in (20, 400))
    for own in (few, many):
        low, middle, high = shares_of(own)
        assert low < middle == D("0.5") < high
    assert shares_of(many)[0] > shares_of(few)[0]
    # The worst tenth lies 1.28 standard deviations below the middle.
    own = OwnShare(100, 0, 50, D(100), D("0.5"))
    spread = D("0.5") * D("1.28") / (D(50) + WEIGHT * SHARE_OF_RATE).sqrt()
    assert shares_of(own)[0] == pytest.approx(D("0.5") - spread)
    assert shares_of(own)[2] == pytest.approx(D("0.5") + spread)


def test_grading_needs_a_price_and_enough_grades() -> None:
    for changes in ({"ten": None}, {"graded": None}, {"graded": Graded(1, 1, 3)}):
        assert grading_range(replace(QUESTION, card=replace(CARD, **changes))) is None


# --- Heat ---


def moved(**changes: Any) -> Moved:
    base: dict[str, Any] = {"day": D(0), "week": D(0), "month": D(0), "quarter": D(0)}
    return Moved(changes.pop("key", 1), changes.pop("characters", ()), **{**base, **changes})


@pytest.mark.parametrize(
    ("changes", "state"),
    [
        ({}, "steady"),
        ({"month": None}, None),
        ({"month": D("0.251")}, "hype"),
        ({"month": D("2")}, "hype"),
        ({"month": D("2.01")}, "doubtful"),
        ({"month": D("-0.66")}, "falling"),
        ({"month": D("-0.67")}, "doubtful"),
        ({"week": D("0.151"), "month": D("0.151")}, "hype"),
        ({"quarter": D("0.51")}, "hype"),
        ({"month": D("0.10"), "quarter": D("0.12")}, "emerging"),
        ({"month": D("0.10"), "week": D("-0.01"), "quarter": D("0.12")}, "steady"),
        # It rose before too, so nothing begins.
        ({"month": D("0.10"), "quarter": D("0.30")}, "steady"),
        ({"month": D("0.10"), "quarter": None}, "steady"),
        ({"month": D("-0.05"), "quarter": D("0.10")}, "cooling"),
        ({"month": D("-0.05"), "quarter": D("0.0")}, "steady"),
        ({"month": D("-0.10"), "quarter": D("0.30")}, "falling"),
    ],
)
def test_a_state_is_read_off_the_changes(changes: dict[str, Any], state: State | None) -> None:
    assert state_of(moved(**changes)) == state


def test_heat_is_the_place_in_its_market() -> None:
    cards = [moved(key=n, month=D(n) / 100) for n in range(4)]
    found = heats([*cards, moved(key="new", month=None)])
    assert [one.place for one in found] == [25, 50, 75, 100, None]


def test_a_character_needs_enough_cards_and_one_card_does_not_lift_it() -> None:
    four = [moved(characters=("Nami",)) for _ in range(4)]
    assert by_character(four) == {}
    wild = moved(characters=("Nami", "Zoro"), month=D(90))
    assert by_character([*four, wild])["Nami"].month == 0
    assert pulse([]).rising is None
    assert pulse([moved(month=D("0.1")), moved()]).rising == D("0.5")


def test_places_are_the_same_in_any_order() -> None:
    chance = random.Random(5)  # noqa: S311
    values = [round(chance.uniform(-1, 1), 1) for _ in range(200)]
    of = dict(zip(values, places_of(values), strict=True))
    chance.shuffle(values)
    assert dict(zip(values, places_of(values), strict=True)) == of
    ordered = [of[value] for value in sorted(of)]
    assert all(a is not None and b is not None and a < b for a, b in pairwise(ordered))


# --- Gates ---

SOUND = Known(
    oddity=None,
    has_number=True,
    fault=None,
    valuation=Valuation(VALUE, None),
    sold=20,
    second_source=True,
)
MEDIAN = replace(VALUE, basis="median", last_sold_on=None, until=TODAY - timedelta(days=8))


@pytest.mark.parametrize(
    ("changes", "closed", "status"),
    [
        ({}, {}, "experimental"),
        ({"oddity": "oversized"}, {"identity": "oversized"}, "rejected"),
        ({"has_number": False}, {"identity": "no_number"}, "rejected"),
        (
            {"warnings": frozenset({"mixed_prints"})},
            {"identity": "mixed_prints", "risk": "mixed_prints"},
            "rejected",
        ),
        ({"fault": "stale"}, {"fresh": "stale"}, "stale"),
        ({"valuation": Valuation(MEDIAN, None)}, {"fresh": "too_old"}, "stale"),
        ({"sold": None}, {"confidence": "few_sold"}, "insufficient"),
        ({"sold": 2}, {"confidence": "few_sold"}, "insufficient"),
        ({"sold": 3}, {}, "experimental"),
        ({"warnings": frozenset({"jumped"})}, {"risk": "jumped"}, "suspicious"),
        ({"warnings": frozenset({"fell"})}, {"risk": "fell"}, "suspicious"),
        ({"warnings": frozenset({"one_day"})}, {"risk": "one_day"}, "suspicious"),
        ({"warnings": frozenset({"cheap_offer"})}, {"risk": "cheap_offer"}, "suspicious"),
        ({"warnings": frozenset({"unusual_ranking"})}, {"risk": "unusual_ranking"}, "suspicious"),
        ({"warnings": frozenset({"few_sales", "tens_flood"})}, {}, "experimental"),
        (
            {"valuation": Valuation(replace(VALUE, confidence="low"), None)},
            {"confidence": "low_confidence"},
            "insufficient",
        ),
        (
            {"valuation": Valuation(None, "no_sales")},
            {"price": "no_sales", "fresh": "no_sales", "confidence": "low_confidence"},
            "insufficient",
        ),
        (
            {
                "valuation": Valuation(None, "contradicted"),
                "warnings": frozenset({"contradicted"}),
            },
            {
                "price": "contradicted",
                "fresh": "contradicted",
                "confidence": "low_confidence",
                "risk": "contradicted",
            },
            "rejected",
        ),
    ],
)
def test_each_gate_closes_for_its_own_reason(
    changes: dict[str, Any], closed: dict[Gate, Reason], status: Status
) -> None:
    verdict = judge(replace(SOUND, **changes), TODAY)
    assert verdict.closed == closed
    assert verdict.is_eligible is (not closed)
    assert status_of(verdict, is_validated=False) == status
    assert (status_of(verdict, is_validated=True) == "verified") is (not closed)


def test_no_score_opens_a_gate() -> None:
    brilliant = replace(SOUND, heat=100.0, factors=100.0, valuation=Valuation(None, "too_few"))
    assert not judge(brilliant, TODAY).is_eligible
    found = scores(brilliant)
    assert (found["market_heat"], found["historical_evidence"]) == ("high", "high")
    assert found["valuation_quality"] == found["grading_economics"] == "unknown"


@pytest.mark.parametrize(
    ("place", "level"), [(80.0, "high"), (79.9, "medium"), (50.0, "medium"), (49.9, "low")]
)
def test_only_the_highest_fifth_is_called_high(place: float, level: str) -> None:
    found = scores(replace(SOUND, heat=place, factors=place))
    assert (found["market_heat"], found["historical_evidence"]) == (level, level)


def test_confidence_is_as_good_as_its_weakest_part() -> None:
    high = replace(SOUND, valuation=Valuation(replace(VALUE, confidence="high"), None))
    assert confidence_of(high) == "high"
    assert confidence_of(SOUND) == "medium"
    assert confidence_of(replace(high, sold=12)) == "medium"
    assert confidence_of(replace(high, sold=None)) == "low"
    assert confidence_of(replace(high, second_source=False)) == "medium"
    assert confidence_of(replace(high, fault="standing")) == "low"


def test_a_ten_that_may_not_hold_closes_grading_only() -> None:
    verdict = judge(SOUND, TODAY)
    assert for_grading(verdict, None).is_eligible
    assert for_grading(verdict, "flood").closed == {"confidence": "flood"}
    # And opens none of the others.
    fallen = judge(replace(SOUND, warnings=frozenset({"fell"})), TODAY)
    assert for_grading(fallen, "flood").closed == {"confidence": "flood", "risk": "fell"}
    assert set(GATES) == {"identity", "price", "fresh", "confidence", "risk"}


def test_nothing_is_validated_by_whoever_built_it() -> None:
    """Only the independent review may change this. Then this test names what it validated."""
    assert not any(registry.is_validated(engine) for engine in registry.MODELS)


# --- Budget ---


def choice(key: int, cost: str, **changes: Any) -> Choice:
    fields = {"characters": (f"C{key}",), "set_name": f"S{key}", "market": key % 3}
    return Choice(key, D(cost), **{**fields, **changes})


def test_a_budget_is_never_filled_up() -> None:
    assert fill([], D(500)).left == 500
    [card] = fill([choice(1, "40")], D(5000)).cards
    assert card.key == 1


@pytest.mark.parametrize("budget", [20, 50, 100, 250, 500, 1000, 2500, 5000, 10000])
def test_every_limit_holds_at_every_budget(budget: int) -> None:
    chance = random.Random(budget)  # noqa: S311
    cards = [
        choice(
            n,
            str(chance.randint(15, 400)),
            characters=tuple(chance.sample("ABCDEFGHIJ", 2)),
            set_name=chance.choice("STUVW"),
            market=chance.choice("xyz"),
        )
        for n in range(200)
    ]
    found = fill(cards, D(budget))
    assert found.cost + found.left == budget
    assert found.cost == sum(card.cost for card in found.cards)
    assert found.left >= 0
    assert len(found.cards) + sum(found.refused.values()) == 200
    assert len(found.cards) <= USUAL.most_cards
    one = D(budget) if budget <= SMALL else max(SMALL, D(budget) * USUAL.one_card)
    assert all(card.cost <= one for card in found.cards)
    names = [name for card in found.cards for name in card.characters]
    assert len(names) == len(set(names))
    sets = [card.set_name for card in found.cards]
    assert all(sets.count(name) <= USUAL.per_set for name in sets)
    for market in "xyz":
        spent = sum((card.cost for card in found.cards if card.market == market), D(0))
        assert spent <= max(one, D(budget) * USUAL.market)


def test_the_first_that_fits_is_taken_and_the_limit_is_named() -> None:
    pair = choice(2, "30", characters=("C1", "X"))
    dear = choice(3, "126")
    found = fill([choice(1, "30"), pair, dear, choice(4, "125")], D(500))
    assert [card.key for card in found.cards] == [1, 4]
    assert found.refused == {"character": 1, "one_card": 1}


def test_a_set_and_the_number_of_cards_are_limited() -> None:
    of_a_set = fill([choice(n, "15", set_name="S", market=n) for n in range(5)], D(500))
    assert ([card.key for card in of_a_set.cards], of_a_set.refused) == ([0, 1, 2], {"set": 2})
    many = fill([choice(n, "15", market=n) for n in range(30)], D(5000))
    assert (len(many.cards), many.refused) == (25, {"most_cards": 5})


def test_what_an_order_costs_from_when_on() -> None:
    """The usual terms: from $75 on, with its shipping, all of an order is taxed."""
    assert (STANDARD.landed(D(70)), STANDARD.landed(D(71))) == (D(75), D(76) * D("1.18"))
