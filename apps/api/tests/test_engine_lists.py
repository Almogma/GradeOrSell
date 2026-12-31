"""From what is known about a card to the lists of the page, without a database.

The retest of the engines planted 67 faults, and 38 of them stayed unnoticed (R4-01): the gates were
tested, and what reaches them was not. All cards and prices are invented.
"""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest

from gradeorsell.core.clock import utcnow
from gradeorsell.modules.buying.facts import Facts
from gradeorsell.modules.buying.rules import Card, Caution, Price, Sold
from gradeorsell.modules.buying.service import STANDARD, Pick, standard_costs
from gradeorsell.modules.graded_sales.source import Month
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.intelligence import api, registry
from gradeorsell.modules.intelligence.assessment import Assessed, Buyer, range_for, warnings_of
from gradeorsell.modules.intelligence.gates import Known, Reason, Warning_, judge
from gradeorsell.modules.intelligence.registry import Engine
from gradeorsell.modules.intelligence.service import (
    Asked,
    Mode,
    explore,
    is_in,
    to_grade,
    undervalued,
)
from gradeorsell.modules.intelligence.signals import Listing
from gradeorsell.modules.intelligence.trading import POSTAGE, Route
from gradeorsell.modules.intelligence.undervalued import deal
from gradeorsell.modules.intelligence.valuation import Basis, Evidence, Refusal, Valuation, Value
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.submissions.own_share import own_share

TODAY = date(2026, 12, 31)
D = Decimal
BUYER = Buyer(STANDARD, standard_costs(), own_share([]))
VALUE = Value(
    amount=D(60),
    low=D(56),
    high=D(66),
    basis="near_mint",
    sales=20,
    since=TODAY - timedelta(days=80),
    last_sold_on=TODAY - timedelta(days=2),
    until=TODAY - timedelta(days=2),
    confidence="medium",
)
NOBODY_KNOWS = Valuation(None, "no_sales")


def tens(*amounts: int, first: int = 1) -> list[Sold]:
    """One a day, going back from `first` days ago."""
    return [Sold(TODAY - timedelta(days=first + n), D(amount)) for n, amount in enumerate(amounts)]


def picked(ten: int, sold: list[Sold] | None = None, **changes: Any) -> Pick:
    """A raw card of $30 whose PSA 10 sold at this price."""
    fields: dict[str, Any] = {"growth": D(0), "released_on": date(2022, 1, 1), **changes}
    caution = fields.pop("caution", None)
    months = fields.pop("months", (Month("2026-11", D(ten), 9),))
    price = Price(D(ten), 10, is_sure=True)
    card = Card(D(30), price, None, Graded(600, 300, 1000), **fields)
    facts = Facts({"10": sold or tens(*10 * [ten])}, {}, months, card.graded, card.growth)
    offer: Any = _Offer(caution)
    return Pick(product(), card, price, offer, 1000, facts, "", utcnow(), 0)


class _Offer:
    """Of an offer only its caution is read here."""

    def __init__(self, caution: Caution | None) -> None:
        self.caution = caution


def product(key: int = 1, **changes: Any) -> PriceProduct:
    fields = {
        "id": UUID(int=key),
        "name": f"Card {key} (001)",
        "number": f"OP01-{key:03}",
        "set_name": f"Set {key}",
        "game_slug": "one-piece",
        "language": "en",
        "rarity": "Rare",
        "finish": "Foil",
        "picture_url": "",
        "url": "",
        "amount": D(60),
        "sold_mixes_prints": False,
    }
    return PriceProduct(**{**fields, **changes})


def assessed(
    key: int = 1,
    *,
    value: Value | None = VALUE,
    asked: str = "37",
    pick: Pick | None = None,
    **changes: Any,
) -> Assessed:
    """Like `assess`, from what is given here. All gates are open unless a change closes one."""
    known = Known(
        oddity=None,
        has_number=True,
        fault=None,
        valuation=Valuation(value, None) if value else NOBODY_KNOWS,
        sold=20,
        second_source=True,
    )
    range_ = range_for(pick, BUYER, TODAY) if pick else None
    known = replace(known, grading=range_, **changes)
    return Assessed(
        product=product(key),
        characters=(f"C{key}",),
        evidence=Evidence(D(60), TODAY, TODAY, asked=D(asked)),
        valuation=known.valuation,
        known=known,
        verdict=judge(known, TODAY),
        deal=deal(value, D(asked), BUYER.route),
        grading=range_,
        pick=pick,
        heat=None,
        signal=None,
        today=TODAY,
    )


def keys(cards: list[Assessed]) -> list[int]:
    return [card.product.id.int for card in cards]


def chosen(*cards: Assessed, mode: Mode = "research") -> list[int]:
    return sorted(keys(explore(cards, Asked(D(10_000), mode)).cards))


# --- Facts become warnings ---

CALM = Listing(
    key=1,
    name="Nami",
    set_name="Set",
    rarity="Rare",
    finish="Foil",
    price=D(100),
    low=D(100),
    released_on=date(2022, 1, 1),
    month_ago=D(100),
    quarter_ago=D(100),
)


@pytest.mark.parametrize(
    ("changes", "warning"),
    [
        ({"card": replace(CALM, month_ago=D(60))}, "jumped"),
        ({"card": replace(CALM, month_ago=D(300))}, "fell"),
        ({"value": Valuation(None, "one_day")}, "one_day"),
        ({"value": Valuation(None, "contradicted")}, "contradicted"),
        ({"offer": deal(VALUE, D(20), BUYER.route)}, "cheap_offer"),
        ({"value": Valuation(replace(VALUE, sales=9), None)}, "few_sales"),
        ({"pick": picked(300, caution="flood")}, "tens_flood"),
        ({"product": product(sold_mixes_prints=True)}, "mixed_prints"),
    ],
)
def test_each_fact_becomes_its_warning(changes: dict[str, Any], warning: Warning_) -> None:
    usual: dict[str, Any] = {
        "product": product(),
        "card": CALM,
        "value": Valuation(VALUE, None),
        "offer": deal(VALUE, D(50), BUYER.route),
        "pick": picked(300),
    }
    assert warnings_of(**usual) == frozenset()
    assert warnings_of(**{**usual, **changes}) == {warning}


# --- What grading rests on ---


def test_only_tens_of_a_quarter_make_the_range() -> None:
    old = tens(*5 * [100], first=91)
    found = range_for(picked(300, [*tens(*10 * [300]), *old]), BUYER, TODAY)
    assert found
    assert [case.ten for case in (found.careful, found.usual, found.hopeful)] == [300] * 3


def test_too_few_tens_have_the_width_of_what_agrees() -> None:
    for sold in (tens(300, 300, 300, 300), [*tens(300, 300), *tens(100, 100, 100, first=91)]):
        found = range_for(picked(300, sold), BUYER, TODAY)
        assert found
        assert [found.careful.ten, found.hopeful.ten] == [225, 375]
    five = range_for(picked(300, tens(290, 295, 300, 305, 310)), BUYER, TODAY)
    assert five
    assert [five.careful.ten, five.hopeful.ten] == [290, 310]


def test_grading_pays_the_postage_to_the_buyer_and_a_dearer_way() -> None:
    def with_fixed(amount: Decimal) -> Buyer:
        costs = replace(BUYER.usual.others, selling_fixed=amount)
        return replace(BUYER, usual=replace(BUYER.usual, others=costs))

    pick = picked(300)
    found = range_for(pick, with_fixed(D("0.4")), TODAY)
    # Somebody who entered the postage by themselves pays nothing on top.
    assert found == range_for(pick, with_fixed(D("0.4") + POSTAGE), TODAY)
    assert found
    # A quarter of the cards in the parcel: four times the way there, and the fee stays.
    small = dict(found.sensitivity)["small_parcel"]
    assert found.usual.average - small == pytest.approx(3 * BUYER.usual.others.grading)


# --- Each list by its own engine ---


def proven(monkeypatch: pytest.MonkeyPatch, *engines: Engine) -> None:
    models = {
        name: replace(model, state="validated" if name in engines else "experimental")
        for name, model in registry.MODELS.items()
    }
    monkeypatch.setattr(registry, "MODELS", models)


def test_no_engine_vouches_for_another(monkeypatch: pytest.MonkeyPatch) -> None:
    """R4-02."""
    resale, grade = assessed(1), assessed(2, asked="58", pick=picked(2000))
    assert chosen(resale, grade) == [1, 2]
    for engines, shown in (
        ((), []),
        # The values under it have to be validated too.
        (("grading", "undervalued"), []),
        (("valuation",), []),
        (("valuation", "grading"), [2]),
        (("valuation", "undervalued"), [1]),
        (("valuation", "undervalued", "grading"), [1, 2]),
    ):
        proven(monkeypatch, *engines)
        assert chosen(resale, grade, mode="validated") == shown
        assert chosen(resale, grade) == [1, 2]
    proven(monkeypatch, "valuation", "grading")
    assert (resale.for_resale, resale.for_grading) == ("experimental", "insufficient")
    assert (grade.for_resale, grade.for_grading) == ("experimental", "verified")
    row = api._assessed(grade, D(1))
    assert row.grading
    assert (row.status, row.grading.status) == ("experimental", "verified")


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({}, None),
        ({"caution": "flood"}, "flood"),
        # What nobody knows is no good news. GE-11
        ({"growth": None}, "ten_unknown"),
        ({"released_on": None}, "ten_unknown"),
        ({"months": ()}, "ten_unknown"),
        ({"months": (Month("2026-11", D(2000), 2),)}, "ten_unknown"),
        ({"months": (Month("2026-11", D(2000), 3),)}, None),
        # The month that runs is no past.
        ({"months": (Month("2026-12", D(2000), 9),)}, "ten_unknown"),
    ],
)
def test_what_is_not_known_about_a_ten_closes_grading(
    changes: dict[str, Any], reason: Reason | None
) -> None:
    card = assessed(asked="58", pick=picked(2000, **changes))
    assert card.grading_verdict.closed == ({"confidence": reason} if reason else {})
    assert chosen(card) == ([] if reason else [1])
    assert card.verdict.is_eligible


def test_a_card_without_grades_is_not_verified_for_grading() -> None:
    assert assessed().grading_verdict.closed == {"confidence": "ten_unknown"}


def test_a_card_that_loses_at_the_low_end_is_shown_and_not_chosen() -> None:
    card = assessed(asked="40")
    assert card.verdict.is_eligible
    assert card.deal
    assert card.deal.gap < 0 < card.deal.usual_gap
    assert keys(undervalued([card])) == [1]
    assert chosen(card) == []


def test_the_widest_margin_and_the_best_careful_case_come_first() -> None:
    assert keys(undervalued([assessed(1, asked="38"), assessed(2), assessed(3, asked="39")])) == [
        2,
        1,
        3,
    ]
    # The second one is only better when all goes well.
    steady = assessed(1, asked="58", pick=picked(500, tens(*10 * [500])))
    wild = assessed(2, asked="58", pick=picked(500, tens(*5 * [200, 1500])))
    assert steady.grading
    assert wild.grading
    assert wild.grading.hopeful.rate > steady.grading.hopeful.rate
    assert keys(to_grade([wild, steady])) == [1, 2]


# --- What the page is told ---


def test_every_amount_is_converted_and_the_range_keeps_its_ends() -> None:
    card = assessed(pick=picked(300))
    row, twice = api._assessed(card, D(1)), api._assessed(card, D(2))
    assert row.value
    assert [row.value.low, row.value.amount, row.value.high] == [56, 60, 66]
    first, second = row.model_dump(), twice.model_dump()
    amounts = [
        ("value", ("low", "amount", "high")),
        ("deal", ("pay", "cost", "resale", "gap", "usual_gap")),
        *(
            (("grading", case), ("ten", "paid", "average", "worst"))
            for case in ("careful", "usual", "hopeful")
        ),
    ]
    for place, names in amounts:
        one, two = first, second
        for step in [place] if isinstance(place, str) else place:
            one, two = one[step], two[step]
        assert {name: D(two[name]) for name in names} == {
            name: pytest.approx(D(one[name]) * 2, abs=D("0.01")) for name in names
        }
    assert (first["price"], second["price"]) == ("60", "120")
    assert (first["asked"], second["asked"]) == ("37", "74")


@pytest.mark.parametrize(
    ("basis", "changes", "counts"),
    [
        ("near_mint", {}, True),
        ("near_mint", {"sold_on": TODAY - timedelta(days=81)}, False),
        ("near_mint", {"sold_on": TODAY}, False),
        ("near_mint", {"condition": None}, False),
        ("near_mint", {"held_back": "worn"}, False),
        ("condition_not_stated", {}, False),
        ("condition_not_stated", {"condition": None}, True),
        ("median", {}, False),
    ],
)
def test_the_page_says_which_sales_are_in_the_value(
    basis: Basis, changes: dict[str, Any], counts: bool
) -> None:
    """R4-08."""
    fields = {"condition": "near_mint", "sold_on": TODAY - timedelta(days=9), "held_back": None}
    sale = MarketSale(**{**fields, **changes})
    assert is_in(replace(VALUE, basis=basis), sale) is counts
    assert not is_in(None, sale)


def test_a_median_alone_never_passes() -> None:
    """R4-07: the page says so instead of waiting for it."""
    route = Route.of(BUYER.terms, BUYER.usual.others)
    for amount in (30, 75, 200, 2000):
        value = replace(
            VALUE, amount=D(amount), low=D(amount) * D("0.75"), high=D(amount), basis="median"
        )
        found = [deal(value, value.amount * part / 100, route) for part in range(1, 100)]
        assert not any(one and one.pays for one in found)


REFUSED: tuple[Refusal, ...] = ("one_day", "contradicted")


@pytest.mark.parametrize("refusal", REFUSED)
def test_a_refused_value_is_also_a_risk(refusal: Refusal) -> None:
    value = Valuation(None, refusal)
    warnings = warnings_of(product(), CALM, value, None, None)
    card = assessed(value=None, valuation=value, warnings=warnings)
    assert card.verdict.closed["risk"] == card.verdict.closed["price"] == refusal
