"""Which cards are worth sending: the rule, and the list that shows only these. All invented."""

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from gradeorsell.modules.grading.scenario import with_sending
from gradeorsell.modules.grading.worth import Graded, Result, judge
from test_cards import NAMI, URL, add, make_collection
from test_graded_prices import ada  # noqa: F401
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import sale

RAW, COST = Decimal(100), Decimal(50)


def result(gain: int | None, is_sure: bool = True) -> Result | None:
    return None if gain is None else Result(Decimal(gain), is_sure)


@pytest.mark.parametrize(
    ("ten", "nine", "graded", "verdict"),
    [
        (result(200), result(20), Graded(50, 40, 100), "safe"),
        (result(200), result(20), None, "safe"),
        (result(None), result(20), None, "safe"),
        (result(200), result(-60), Graded(80, 15, 100), "likely"),
        # A 10 is too rare: 0.2 * 200 - 0.6 * 60 - 0.2 * 150 = -26.
        (result(200), result(-60), Graded(20, 60, 100), "unlikely"),
        # So little that it is not worth the wait: 0.35 * 200 - 0.65 * 90 = 11.5 of 150.
        (result(200), result(-90), Graded(35, 65, 100), "unlikely"),
        # Nearly every copy gets less than a 9.
        (result(500), result(20), Graded(1, 9, 100), "unlikely"),
        (result(200), result(-60), None, "promising"),
        (result(200), result(-60), Graded(29, 0, 29), "promising"),
        (result(50), result(-60), None, "no_shares"),
        (result(200), None, None, "no_shares"),
        (result(200, is_sure=False), result(-60), Graded(80, 15, 100), "unsure"),
        (result(200), result(20, is_sure=False), Graded(80, 15, 100), "likely"),
        # Without a price for a 9, such a copy counts as lost: 0.8 * 200 - 0.2 * 150.
        (result(200), None, Graded(80, 20, 100), "likely"),
        (result(200), None, Graded(40, 60, 100), "unlikely"),
        (result(-10), result(-60), Graded(99, 1, 100), "does_not_pay"),
        (None, result(-60), Graded(99, 1, 100), "unknown"),
        (None, None, Graded(99, 1, 100), "unknown"),
    ],
)
def test_what_is_worth_sending(
    ten: Result | None, nine: Result | None, graded: Graded | None, verdict: str
) -> None:
    assert judge(ten, nine, RAW, COST, graded).verdict == verdict


def test_the_numbers_behind_it() -> None:
    found = judge(result(200), result(-60), RAW, COST, Graded(80, 15, 100))
    # A single copy gets 60% of the tens: 48 of 100, then 39 nines and 13 of less.
    assert found.average == Decimal("53.1")
    assert found.average_return is not None
    assert round(found.average_return, 4) == Decimal("0.3540")
    # By the user's own results it can be more.
    own = judge(result(200), result(-60), RAW, COST, Graded(80, 15, 100), Decimal(1))
    assert own.average == Decimal("143.5")
    # 60 of 260 have to be a 10.
    assert found.needed_share is not None
    assert round(found.needed_share, 4) == Decimal("0.2308")
    assert judge(result(200), result(20), None, COST, None).verdict == "unknown"


def test_sending_is_added_to_costs_that_came_from_our_estimates() -> None:
    listed = {"currency": "USD", "fees": "price_list", "shipping": "5.7"}
    assert with_sending(listed, lambda amount: amount)["sending"] == Decimal("2.50")
    for known in (listed | {"sending": "0"}, listed | {"fees": "own", "grading_fee": "30"}):
        assert with_sending(known, lambda amount: amount) == known


def worth(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/worth-grading", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_list_has_only_what_is_worth_sending(
    ada: TestClient,  # noqa: F811
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    raw = [replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-00{n}") for n in range(1, 6)]
    publish(*(replace(card, quote=usd("100")) for card in raw))
    binder = make_collection(ada)
    cards = [add(ada, binder, NAMI | {"number": card.number}).json()[0] for card in raw]
    [safe, likely, rare, waiting, doubtful] = cards
    # The newest copy stands for all copies of a printing.
    [copy] = add(ada, binder, NAMI | {"number": "OP01-002"}).json()

    def sell(card: str, amount: str, times: int = 5, grade: str = "10") -> None:
        for _ in range(times):
            done = ada.post(f"{URL}/{card}/sales", json=sale(amount, 1) | {"grade": grade})
            assert done.status_code == 201, done.text

    sell(safe, "400")
    sell(safe, "200", grade="9")
    for card in (likely, rare, waiting):
        sell(card, "400")
        sell(card, "80", grade="9")
    sell(doubtful, "30000", times=3)
    link = """
        INSERT INTO sale_links
            (workspace_id, variant_id, provider, status, entry, checked_at, graded)
        SELECT workspace_id, variant_id, 'assetra', 'automatic', '{"external_id": "1"}', now(),
            CAST(:graded AS jsonb)
        FROM owned_cards WHERE id = :card
    """
    with owner_engine.begin() as connection:
        for card, ten in ((safe, 20), (likely, 80), (rare, 10)):
            graded = f'{{"ten": {ten}, "nine": {95 - ten}, "total": 100}}'
            connection.execute(text(link), {"card": card, "graded": graded})
    body = worth(ada)
    assert [item["price"]["card"]["id"] for item in body["items"]] == [safe, copy, waiting]
    assert body["counts"] == {
        "safe": 1,
        "likely": 1,
        "unlikely": 1,
        "promising": 1,
        "unsure": 1,
    }
    [first, second, third] = body["items"]
    assert (first["verdict"], second["verdict"]) == ("safe", "likely")
    assert second["shares"] == {"ten": "0.8", "nine": "0.15", "lower": "0.05", "graded": 100}
    assert second["price"]["copies"] == 2
    # 60% of PSA's rate of tens and not all of it: 48 tens, 39 nines, and 13 that are lost.
    of_ten, of_nine = (Decimal(row["versus_raw"]) for row in second["price"]["prices"])
    lost = Decimal(second["price"]["raw_net"]) + Decimal(second["cost"])
    expected = (48 * of_ten + 39 * of_nine - 13 * lost) / 100
    assert Decimal(second["average"]) == pytest.approx(expected, abs=Decimal("0.02"))
    assert Decimal(second["average_return"]) >= Decimal("0.1")
    assert 0 < Decimal(second["needed_share"]) < 1
    assert first["needed_share"] is None
    assert (third["verdict"], third["average"], third["shares"]) == ("promising", None, None)
    # One of the first and two of the second.
    assert body["copies"] == 3
    assert Decimal(body["cost"]) == 3 * Decimal(first["cost"])
    assert [item["price"]["card"]["id"] for item in worth(ada, q="OP01-002")["items"]] == [copy]

    # The page of a card says the same as the list, also about a card that is not on it.
    one = ada.get(f"{URL}/{copy}/worth").json()
    assert one == second | {"price": second["price"] | {"copies": 1}}
    for grade in one["price"]["prices"]:
        tied_up = Decimal(one["price"]["raw_net"]) + Decimal(one["cost"])
        assert Decimal(grade["rate"]) == pytest.approx(
            Decimal(grade["versus_raw"]) / tied_up, abs=Decimal("0.001")
        )
    assert ada.get(f"{URL}/{rare}/worth").json()["verdict"] == "unlikely"

    # The tiles ask for one page of the collection. Each copy gets the prices of its printing.
    tiles = "/api/v1/graded-prices/cards"
    asked = {"ids": [copy, likely, safe]}
    found = {item["card_id"]: item for item in ada.get(tiles, params=asked).json()}
    assert set(found) == {copy, likely, safe}
    assert found[copy]["prices"] == found[likely]["prices"] == one["price"]["prices"]
    assert found[safe]["prices"] == first["price"]["prices"]
    assert [grade["population"] for grade in found[copy]["prices"]] == [80, 15]
    assert found[copy]["population"] == second["price"]["population"] == 100
    # Nothing is known about this one yet, and that is not zero.
    assert [grade["population"] for grade in third["price"]["prices"]] == [None, None]
    assert third["price"]["population"] is None

    # Dearer sending can take a card off the list.
    ada.put("/api/v1/grading-costs", json=USUAL | {"sending": "500"})
    assert worth(ada)["items"] == []
