"""The chance of a 10 by the user's own results. Every card and grade is invented."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.submissions.own_share import own_share
from gradeorsell.modules.submissions.returns import Returned
from test_cards import add, make_collection
from test_graded_sales import Source, source  # noqa: F401
from test_pricing import publish  # noqa: F401
from test_submissions import ok, results, start
from test_worth_buying import listed, market  # noqa: F401

D = Decimal


def cards(tens: int, others: int, rate: str | None) -> list[Returned]:
    known = None if rate is None else D(rate)
    return [Returned(number < tens, known) for number in range(tens + others)]


@pytest.mark.parametrize(
    ("returned", "share"),
    [
        ([], "0.6"),
        # Too few to say anything, however good they are.
        (cards(19, 0, "0.5"), "0.6"),
        # As good as assumed: it stays, with any number of them.
        (cards(6, 14, "0.5"), "0.6"),
        (cards(60, 140, "0.5"), "0.6"),
        # None of 20, where 10 were expected: half way to nothing.
        (cards(0, 20, "0.5"), "0.3"),
        # The same with 200 is hardly an assumption any more: 6 of 110.
        (cards(0, 200, "0.5"), "0.05"),
        # 45 tens and 6 of the assumption, among 50 and 10.
        (cards(45, 55, "0.5"), "0.85"),
        # Cards that hardly ever get a 10 say little about it: 0 of 1 expected.
        (cards(0, 20, "0.05"), "0.55"),
        # Never above PSA's own rate.
        (cards(100, 0, "0.5"), "1"),
        # Without a rate there is nothing to compare with.
        (cards(100, 0, None), "0.6"),
    ],
)
def test_the_share(returned: list[Returned], share: str) -> None:
    assert own_share(returned).share.quantize(D("0.01")) == D(share)


def test_only_cards_with_a_rate_count() -> None:
    found = own_share([*cards(4, 15, "0.5"), *cards(5, 5, None)])
    assert (found.results, found.without_rate, found.tens) == (19, 10, 4)
    assert not found.is_own


# --- With recorded submissions ---------------------------------------------------------------


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def know_rate(engine: Engine, ten: int, total: int) -> None:
    """What PSA gave to every printing that somebody owns."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO sale_links (workspace_id, variant_id, provider, status, graded) "
                "SELECT DISTINCT workspace_id, variant_id, 'assetra', 'none', "
                "jsonb_build_object('ten', :ten, 'nine', 0, 'total', :total, "
                "'grades', '{}'::jsonb) FROM owned_cards"
            ),
            {"ten": ten, "total": total},
        )


def send(browser: TestClient, count: int, *grades: str, **change: Any) -> None:
    ids = add(browser, make_collection(browser, str(change)), quantity=count).json()
    ok(results(browser, start(browser, ids, **change), *grades))


def test_recorded_results_replace_the_assumption(
    market: Source,  # noqa: F811
    ada: TestClient,
    register: Register,
    owner_engine: Engine,
) -> None:
    collect.collect(get_redis())
    before = listed(ada)
    assert before["plan"]["share_of_rate"] == "0.6"
    assert (before["own"]["is_used"], before["own"]["results"]) == (False, 0)
    send(ada, 20, *["10"] * 2, *["9"] * 18)
    # Grades of another company say nothing about PSA.
    send(ada, 3, *["10"] * 3, company="BGS")
    assert listed(ada)["own"] | {"share": ""} == {
        "is_used": False,
        "results": 0,
        "needed": 20,
        "without_rate": 20,
        "tens": 0,
        "expected": "0",
        "share": "",
    }

    know_rate(owner_engine, ten=50, total=100)
    after = listed(ada)
    # 2 tens and the 6 of the assumption, among 10 and 10 that were expected.
    assert after["plan"]["share_of_rate"] == after["own"]["share"] == "0.4"
    assert (after["own"]["is_used"], after["own"]["tens"]) == (True, 2)
    assert Decimal(after["own"]["expected"]) == 10
    [card] = after["items"]
    assert Decimal(card["average"]["chance"]) == D("0.8") * D("0.4")
    # A share that was chosen wins.
    chosen = listed(ada, share_of_rate="0.7")
    assert (chosen["plan"]["share_of_rate"], chosen["own"]["is_used"]) == ("0.7", False)
    # The results of one user are nobody else's.
    assert listed(register("bob@example.com"))["plan"]["share_of_rate"] == "0.6"


def test_a_rate_of_few_copies_does_not_count(ada: TestClient, owner_engine: Engine) -> None:
    send(ada, 1, "10")
    know_rate(owner_engine, ten=5, total=10)
    own = listed(ada)["own"]
    assert (own["results"], own["without_rate"]) == (0, 1)
