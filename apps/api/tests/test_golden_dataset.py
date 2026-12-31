"""Real cards of one day, against what an independent calculation expects of them.

The owner asked for this set in the audit of 2026-12-30, so it is the one place where the tests hold
real public prices. No expected value comes from this application. Where each one is from is in
docs/audits/tcg-market-intelligence-brain, file 12. A test marked as an expected failure is a defect
that the audit found. It turns red once the defect is mended: take the mark off then.
"""

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from gradeorsell.modules.buying import facts
from gradeorsell.modules.buying.rules import (
    ENOUGH_NINES,
    ENOUGH_TENS,
    Card,
    Terms,
    careful_price,
    judge,
    left,
)
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.fees import charge_for
from gradeorsell.modules.intelligence.signals import Listing, Signal, rank

GOLDEN = json.loads(
    (
        Path(__file__).parents[3] / "docs/audits/tcg-market-intelligence-brain/golden/golden.json"
    ).read_text(encoding="utf-8")
)
D = Decimal
TODAY = date.fromisoformat(GOLDEN["about"]["as_of"])
READ_ON = date(2026, 12, 30)
ASSUMED = GOLDEN["about"]["assumptions"]
COSTS = Costs(
    grading=D(ASSUMED["sending_and_return"]),
    selling_rate=D(ASSUMED["selling_rate"]),
    selling_fixed=D(ASSUMED["selling_fixed"]),
)
TERMS = Terms(
    share_of_rate=D(ASSUMED["share_of_psa_rate"]),
    shipping=D(ASSUMED["shipping"]),
    tax_rate=D(ASSUMED["tax_rate"]),
    tax_from=D(ASSUMED["tax_from"]),
)


MENDED = {"MD-01", "MD-04", "TC-01", "TC-02", "TC-07"}
"""Findings that are repaired. Their cards have to be left out, although `may_be_ranked`, which was
written from the rules of that day, says that these let them pass."""


NOT_CONFIRMED = {"Kingdra (H14)"}
"""Its price is right, by a source that the application does not have. Of cards up to 2016 it leaves
out all without a second source, because 38 of 41 such prices were wrong. Agreed with the auditor,
who asked for the exception to be named."""


def finding(card: dict[str, Any], field: str) -> str:
    return str(card[field][1] if field == "character" else card[field])


def by_kind(field: str | None = None) -> list[Any]:
    """The raw cards. With a field: those that have it. A defect that is still open has to fail."""
    if field is None:
        return [pytest.param(card, id=card["kind"]) for card in GOLDEN["raw"]]
    return [
        pytest.param(
            card,
            id=card["kind"],
            marks=[]
            if finding(card, field) in MENDED
            else pytest.mark.xfail(strict=True, reason=finding(card, field)),
        )
        for card in GOLDEN["raw"]
        if card[field]
    ]


def amount(value: str | None) -> Decimal | None:
    return None if value is None else D(value)


def moved_on(card: dict[str, Any]) -> date:
    """The first week of the price of today, as the server works it out from its own past prices."""
    since = TODAY
    for day, price in reversed(card["prices"]):
        if D(price) != D(card["price"]):
            break
        since = date.fromisoformat(day)
    return since


def ranked(card: dict[str, Any]) -> list[Signal]:
    listing = Listing(
        key=card["product"],
        name=card["name"],
        set_name=card["set"],
        rarity=card["rarity"],
        finish=card["finish"],
        price=D(card["price"]),
        low=amount(card["lowest_offer"]),
        released_on=date.fromisoformat(card["listed_release"]),
        month_ago=amount(card["month_ago"]),
        quarter_ago=amount(card["quarter_ago"]),
        first_priced_on=date.fromisoformat(card["first_price_on"]),
        priced_on=TODAY,
        moved_on=moved_on(card),
    )
    return rank([listing], TODAY)


@pytest.mark.parametrize("card", by_kind())
def test_a_card_is_ranked_and_warned_of_by_the_written_rules(card: dict[str, Any]) -> None:
    found = ranked(card)
    is_left_out = card["must_be_left_out"] in MENDED or card["name"] in NOT_CONFIRMED
    assert bool(found) == (card["expected"]["may_be_ranked"] and not is_left_out)
    assert all(signal.jumped == card["expected"]["jumped"] for signal in found)


@pytest.mark.parametrize("card", by_kind())
def test_a_raw_card_costs_and_leaves_what_it_should(card: dict[str, Any]) -> None:
    price = D(card["price"])
    assert float(TERMS.landed(price)) == pytest.approx(float(card["expected"]["cost"]), abs=1e-5)
    after_sale = left(price, COSTS, lambda _: D(0))
    assert float(after_sale) == pytest.approx(float(card["expected"]["left_after_sale"]), abs=1e-5)


@pytest.mark.parametrize("card", by_kind("must_be_left_out"))
def test_a_card_that_nobody_should_be_advised_to_buy_is_left_out(card: dict[str, Any]) -> None:
    assert not ranked(card)


@pytest.mark.parametrize("card", by_kind("character"))
def test_a_card_belongs_to_the_character_it_shows(card: dict[str, Any]) -> None:
    assert card["character"][0] in ranked(card)[0].characters


@pytest.mark.parametrize("item", [pytest.param(item, id=item["name"]) for item in GOLDEN["graded"]])
def test_grading_a_card_brings_what_it_should(item: dict[str, Any]) -> None:
    known = facts.from_store({**item, "quarter": {}, "new_tens": None})
    raw = D(item["raw"])
    fee = charge_for(raw, has_bulk=False).amount
    offer = judge(
        Card(
            price=raw,
            ten=careful_price(known.sold["10"], READ_ON, enough=ENOUGH_TENS),
            nine=careful_price(known.sold["9"], READ_ON, enough=ENOUGH_NINES),
            graded=known.graded,
            growth=None,
            released_on=TODAY - timedelta(days=400),
        ),
        Costs(COSTS.grading + fee, COSTS.selling_rate, COSTS.selling_fixed),
        lambda value: max(D(0), charge_for(value, has_bulk=False).amount - fee),
        TERMS,
        READ_ON,
    )
    assert offer is not None
    found = {
        "p10": offer.odds.ten,
        "p9": offer.odds.nine,
        "paid": offer.paid,
        "profit": offer.profit,
        "if_ten": offer.if_ten,
        "if_nine": offer.if_nine,
        "if_low": offer.if_lower,
        "needed": offer.needed,
    }
    assert {key: None if value is None else float(value) for key, value in found.items()} == (
        pytest.approx(item["expected"], abs=1e-5)
    )
