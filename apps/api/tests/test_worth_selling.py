"""When a raw card is worth selling: the rule, and the list. All prices are invented."""

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.modules.grading.worth import Verdict
from gradeorsell.modules.recommendations.rules import Reason
from gradeorsell.modules.selling.worth import Offer, Year, judge
from test_cards import NAMI, URL, add, make_collection
from test_notifications import Later, later  # noqa: F401
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import sale
from test_submissions import start

FALLING, RISING = Reason("price_falling"), Reason("price_rising")
STEEP = Reason("price_falling", fraction=Decimal("-0.66"), days=90)
UNSTABLE = Reason("price_unstable", fraction=Decimal("-0.66"), days=90)
STALE = Reason("price_stale", days=20)
AT_HIGH = Year(Decimal(50), Decimal(100), Decimal(97))


@pytest.mark.parametrize(
    ("net", "grading", "market", "year", "copies", "offer"),
    [
        (None, "unknown", [], None, 1, Offer("unknown")),
        ("80", "safe", [FALLING], AT_HIGH, 2, Offer("grade")),
        ("80", "likely", [], None, 1, Offer("grade")),
        ("0", "does_not_pay", [], None, 1, Offer("too_little")),
        ("4.99", "does_not_pay", [], None, 1, Offer("too_little")),
        ("5", "does_not_pay", [], None, 1, Offer("sell", ("grading_does_not_pay",))),
        ("80", "unlikely", [], None, 1, Offer("sell", ("grading_does_not_pay",))),
        # Not known whether grading pays, so it takes something that speaks for selling.
        ("80", "unknown", [], None, 1, Offer("open")),
        ("80", "promising", [], None, 1, Offer("open")),
        ("80", "unknown", [FALLING], None, 1, Offer("consider", ("price_falling",))),
        ("80", "unsure", [], AT_HIGH, 2, Offer("consider", ("near_high", "spare_copy"))),
        # A rising price is kept, and a doubtful one is looked at first.
        ("80", "does_not_pay", [RISING], None, 1, Offer("keep", ("grading_does_not_pay",))),
        # Half the price or more in 90 days: the price before it was hardly a real one.
        ("80", "unknown", [STEEP], None, 1, Offer("check", (), (UNSTABLE,))),
        ("80", "unknown", [STALE, RISING], None, 1, Offer("check", (), (STALE,))),
    ],
)
def test_when_to_sell(
    net: str | None,
    grading: Verdict,
    market: list[Reason],
    year: Year | None,
    copies: int,
    offer: Offer,
) -> None:
    amount = None if net is None else Decimal(net)
    assert judge(amount, Decimal(5), grading, market, year, copies) == offer


@pytest.mark.parametrize(
    ("low", "now", "is_near"),
    [("80", "95", True), ("80", "94.9", False), ("81", "100", False), ("10", "100", True)],
)
def test_a_high_needs_a_year_that_moved(low: str, now: str, is_near: bool) -> None:
    assert Year(Decimal(low), Decimal(100), Decimal(now)).is_near_high is is_near


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def selling(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/worth-selling", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_list_says_what_a_sale_leaves_and_why(
    ada: TestClient,
    register: Register,
    publish: Sync,  # noqa: F811
    later: Later,  # noqa: F811
) -> None:
    done, falling, rising, spare, cheap, quiet = [
        replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-00{n}") for n in range(1, 7)
    ]
    publish(
        *(replace(card, quote=usd("100")) for card in (done, falling, spare, quiet)),
        replace(rising, quote=usd("80")),
        replace(cheap, quote=usd("0.3")),
    )
    ada.put("/api/v1/grading-costs", json=USUAL)
    binder = make_collection(ada)

    def owned(number: str, quantity: int = 1) -> list[str]:
        return add(ada, binder, NAMI | {"number": number}, quantity=quantity).json()  # type: ignore[no-any-return]

    cards = {name: owned(f"OP01-00{n}") for n, name in ((1, "done"), (2, "falling"), (3, "rising"))}
    spares = owned("OP01-004", quantity=2)
    owned("OP01-005")
    owned("OP01-006")
    later(200)
    # The high of the year, for the first card only.
    publish(replace(done, quote=usd("50")))
    later(180)
    publish(
        replace(done, quote=usd("52")),
        replace(falling, quote=usd("85")),
        *(replace(card, quote=usd("99")) for card in (spare, quiet)),
        replace(rising, quote=usd("95")),
        replace(cheap, quote=usd("0.31")),
    )
    for _ in range(5):
        found = ada.post(f"{URL}/{cards['done'][0]}/sales", json=sale("55", 1) | {"grade": "10"})
        assert found.status_code == 201, found.text

    body = selling(ada)
    rows = {row["card"]["id"]: row for row in body["items"]}
    first = rows[cards["done"][0]]
    assert (first["state"], first["grading"]) == ("sell", "does_not_pay")
    assert first["signals"] == ["grading_does_not_pay"]
    assert (first["raw_value"], first["of_high"]) == ("52", "0.52")
    second = rows[cards["falling"][0]]
    assert (second["state"], second["signals"]) == ("consider", ["price_falling"])
    assert second["change_90"] == "-0.15"
    [both] = [row for row in body["items"] if row["card"]["id"] in spares]
    assert (both["copies"], both["signals"]) == (2, ["spare_copy"])
    assert body["total"] == 3
    assert {state: total["copies"] for state, total in body["totals"].items()} == {
        "sell": 1,
        "consider": 3,
        "keep": 1,
        "too_little": 1,
        "open": 1,
    }
    expected = Decimal(second["net"]) + 2 * Decimal(both["net"])
    assert Decimal(body["totals"]["consider"]["net"]) == pytest.approx(
        expected, abs=Decimal("0.02")
    )

    # The most money first, or the largest fall, or a state of its own.
    assert [row["net"] for row in body["items"]] == sorted(
        (row["net"] for row in body["items"]), key=Decimal, reverse=True
    )
    assert selling(ada, sort="falling")["items"][0]["card"]["id"] == cards["falling"][0]
    assert selling(ada, sort="high")["items"][-1]["card"]["id"] == cards["done"][0]
    [kept] = selling(ada, state="keep")["items"]
    assert kept["card"]["id"] == cards["rising"][0]
    assert selling(ada, min_net="1000")["items"] == []
    page = selling(ada, limit="1", offset="1")
    assert (len(page["items"]), page["total"]) == (1, 3)

    # A copy that waits for its grade cannot be sold, so the other one is no spare.
    start(ada, [spares[0]])
    assert selling(ada)["total"] == 2

    assert selling(register("ben@example.com"))["totals"] == {}
