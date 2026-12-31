"""Prices that a user waits for, of any card of the market. Every card and price is invented."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.buying.models import MarketCard, MarketSet
from gradeorsell.modules.messaging import texts
from gradeorsell.modules.notifications.values import WatchReached
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.watchlist import service
from test_buy_alerts import Price, price  # noqa: F401
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_graded_sales import Source, sold, source  # noqa: F401
from test_notifications import alerts, check
from test_pricing import publish  # noqa: F401
from test_worth_buying import ada, market  # noqa: F401

LIST = "/api/v1/watchlist"
Watch = Callable[..., None]


@pytest.fixture
def nami(price: Price, ada: TestClient) -> str:  # noqa: F811
    """The parallel, which costs 100 raw and sells for 400 with a PSA 10."""
    price("100")
    return str(found(ada, "nami parallel")[0]["printing"]["id"])


@pytest.fixture
def watch(nami: str, ada: TestClient) -> Watch:  # noqa: F811
    def run(grade: str, direction: str, amount: str) -> None:
        body = {"product_id": nami, "grade": grade, "direction": direction, "amount": amount}
        response = ada.post(LIST, json=body)
        assert response.status_code == 204, response.text

    return run


def found(browser: TestClient, words: str) -> Any:
    response = browser.get(f"{LIST}/cards", params={"q": words})
    assert response.status_code == 200, response.text
    return response.json()


def watched(browser: TestClient) -> Any:
    return browser.get(LIST).json()["items"]


def look_up() -> None:
    collect.collect(get_redis(), (), service.to_look_up())


def test_any_card_can_be_found_with_its_prices(nami: str, ada: TestClient) -> None:  # noqa: F811
    look_up()
    dear, plain = found(ada, "op01 nami")
    assert (dear["printing"]["id"], dear["raw"]["amount"], dear["ten"]["amount"]) == (
        nami,
        "100",
        "400",
    )
    assert (dear["ten"]["sales"], dear["ten"]["is_sure"], dear["raw"]["sales"]) == (6, True, None)
    # Nobody asked about the plain one, so its sales are not known.
    assert plain["ten"] is None
    assert found(ada, "100% nami") == []
    assert ada.get(f"{LIST}/cards", params={"q": " a "}).json() == []


def test_a_raw_card_is_told_once_when_it_falls(
    watch: Watch,
    price: Price,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    watch("raw", "below", "80")
    [row] = watched(ada)
    assert (row["grade"], row["now"]["amount"], row["reached_at"]) == ("raw", "100", None)
    assert check() == 0
    price("79")
    assert (check(), check()) == (1, 0)
    [alert] = alerts(ada, kind="watch")
    told = alert["watch"]
    assert alert["card"] is None
    assert (told["name"], told["version"], told["grade"]) == ("Nami", "Parallel", "raw")
    assert (told["target"], told["amount"], told["sales"]) == ("80", "79", None)
    assert watched(ada)[0]["reached_at"]
    # Another price waits again, and takes the place of the first.
    watch("raw", "above", "90")
    [row] = watched(ada)
    assert (row["direction"], row["reached_at"]) == ("above", None)
    assert check() == 0


def test_a_ten_is_told_by_sales_that_are_sure(
    watch: Watch,
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    watch("10", "below", "350")
    assert watched(ada)[0]["now"] is None
    assert check() == 0
    look_up()
    assert (watched(ada)[0]["now"]["amount"], check()) == ("400", 0)

    def sells_for(amount: int, times: int) -> None:
        market.sales["10"] = [sold(amount, day) for day in range(1, times + 1)]
        with session_scope() as session:
            session.execute(update(MarketCard).values(checked_at=utcnow() - timedelta(days=1)))
        look_up()

    # Three sales are too few to say it, so it goes on waiting.
    sells_for(300, 3)
    [row] = watched(ada)
    assert (row["now"]["amount"], row["now"]["is_sure"], check()) == ("300", False, 0)
    sells_for(300, 6)
    assert check() == 1
    [alert] = alerts(ada, kind="watch")
    assert (alert["watch"]["grade"], alert["watch"]["sales"]) == ("10", 6)
    # Nobody waits for it any more, so its sales are asked about like all others.
    assert service.to_look_up() == []


def test_a_watched_ten_is_looked_up_every_day(
    watch: Watch,
    market: Source,  # noqa: F811
) -> None:
    watch("10", "above", "500")
    look_up()

    def asked_after(age: timedelta) -> int:
        with session_scope() as session:
            session.execute(update(MarketCard).values(checked_at=utcnow() - age))
        before = len(market.asked)
        look_up()
        return sum(request.url.path.startswith("/comps/") for request in market.asked[before:])

    assert asked_after(timedelta(hours=10)) == 0
    assert asked_after(timedelta(hours=21)) == 1


def test_what_is_asked_first_is_shared_by_all(
    nami: str,
    watch: Watch,
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    register: Register,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with session_scope() as session:
        mine = [str(key) for key in session.scalars(select(PriceProduct.id).limit(2))]
    mine.sort(key=nami.__eq__)
    bob = register("bob@example.com")
    for browser, key in [(ada, mine[0]), (ada, mine[1]), (bob, mine[1])]:
        body = {"product_id": key, "grade": "10", "direction": "below", "amount": "1"}
        assert browser.post(LIST, json=body).status_code == 204
    # The first of each, and no card twice.
    assert sorted(map(str, service.to_look_up())) == sorted(mine)
    look_up()
    with session_scope() as session:
        session.execute(update(MarketCard).values(checked_at=utcnow() - timedelta(hours=21)))
    monkeypatch.setattr(collect, "MOST_WATCHED", 0)
    before = len(market.asked)
    look_up()
    assert not [one for one in market.asked[before:] if one.url.path.startswith("/comps/")]


def test_old_prices_tell_nothing(watch: Watch, ada: TestClient) -> None:  # noqa: F811
    look_up()
    watch("10", "below", "500")
    watch("raw", "below", "500")
    old = utcnow() - timedelta(days=30)
    with session_scope() as session:
        session.execute(update(MarketCard).values(checked_at=old))
        session.execute(update(PriceProduct).values(seen_at=old))
    assert {row["now"]["is_sure"] for row in watched(ada)} == {False}
    # There is one that the source is silent.
    check()
    assert alerts(ada, kind="watch") == []


def test_the_list_is_private_and_has_an_end(
    watch: Watch,
    nami: str,
    ada: TestClient,  # noqa: F811
    register: Register,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    watch("raw", "below", "80")
    [row] = watched(ada)
    bob = register("bob@example.com")
    assert watched(bob) == []
    assert bob.delete(f"{LIST}/{row['id']}").status_code == 404
    monkeypatch.setattr(service, "MOST", 1)
    body = {"product_id": nami, "grade": "10", "direction": "below", "amount": "5"}
    refused = ada.post(LIST, json=body)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "watchlist_full")
    # The one that is there can still change.
    watch("raw", "below", "70")
    assert ada.delete(f"{LIST}/{watched(ada)[0]['id']}").status_code == 204
    assert watched(ada) == []
    unknown = body | {"product_id": "00000000-0000-0000-0000-000000000000"}
    assert ada.post(LIST, json=unknown).status_code == 404
    assert ada.post(LIST, json=body | {"amount": "0"}).status_code == 422


def test_presses_at_the_same_moment_make_one(watch: Watch, ada: TestClient) -> None:  # noqa: F811
    for _ in range(5):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda amount: watch("raw", "below", str(amount)), range(1, 9)))
        [row] = watched(ada)
        assert ada.delete(f"{LIST}/{row['id']}").status_code == 204


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("en", "Nami OP01-016 PSA 10 is at the price you wait for, 350.00 USD, or below: 300.00"),
        ("he", "Nami OP01-016 PSA 10 במחיר שחיכית לו, 350.00 USD, או מתחתיו: 300.00"),
    ],
)
def test_the_message_says_what_it_rests_on(nami: str, locale: str, expected: str) -> None:
    told = WatchReached.model_validate(
        {
            "product_id": nami,
            "name": "Nami",
            "number": "OP01-016",
            "version": "",
            "set_name": "",
            "language": "en",
            "grade": "10",
            "direction": "below",
            "target": "350",
            "amount": "300",
            "currency": "USD",
            "sales": 6,
            "last_sold_on": "2026-12-28",
        }
    )
    body = texts.alerts(locale, [("", told)], 1, "").body
    plain = body.translate({0x2066: None, 0x2069: None})
    assert expected in plain
    assert "6" in plain
    assert "2026-12-28" in plain
    raw = replace_grade(told)
    assert "RAW" in texts.alerts(locale, [("", raw)], 1, "").body


def replace_grade(told: WatchReached) -> WatchReached:
    return told.model_copy(update={"grade": "raw", "sales": None})


def doubt(product_id: str, **values: Any) -> None:
    with session_scope() as session:
        session.execute(update(PriceProduct).where(PriceProduct.id == product_id).values(**values))


@pytest.mark.parametrize("values", [{"fault": "standing"}, {"sold": 60}])
def test_a_raw_price_that_may_be_wrong_tells_nothing(
    values: dict[str, Any],
    nami: str,
    watch: Watch,
    ada: TestClient,  # noqa: F811
) -> None:
    watch("raw", "below", "100")
    doubt(nami, **values)
    [row] = watched(ada)
    # The market price, and never the sales in its place: that change would look like a fall.
    assert (row["now"]["amount"], row["now"]["is_sure"]) == ("100", False)
    assert check() == 0
    doubt(nami, fault=None, sold=None)
    assert check() == 1


def test_a_few_cheap_sales_do_not_use_up_a_watch(
    watch: Watch,
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    watch("10", "below", "350")

    def sells_for(*amounts: int) -> None:
        market.sales["10"] = [sold(amount, day) for day, amount in enumerate(amounts, 1)]
        with session_scope() as session:
            session.execute(update(MarketCard).values(checked_at=utcnow() - timedelta(days=1)))
        look_up()

    # The newest five have a middle of 340, and that of all ten is 345.
    sells_for(340, 340, 340, 340, 400, 340, 350, 400, 400, 400)
    assert watched(ada)[0]["now"]["amount"] == "345"
    assert check() == 0
    sells_for(340, 340, 340, 340, 400, 340, 350, 350, 400, 400)
    assert check() == 1


def test_a_card_that_the_source_does_not_know_is_not_waited_for(
    nami: str,
    watch: Watch,
    ada: TestClient,  # noqa: F811
) -> None:
    watch("10", "below", "350")
    assert watched(ada)[0]["is_unknown"] is False
    with session_scope() as session:
        session.execute(delete(MarketCard))
    # Its set was not read yet, so it may still be found.
    assert watched(ada)[0]["is_unknown"] is False
    with session_scope() as session:
        product = session.get_one(PriceProduct, nami)
        session.add(
            MarketSet(
                game_slug=product.game_slug,
                language=product.language,
                set_name=product.set_name,
                external_key="op01",
                read_at=utcnow(),
            )
        )
    assert watched(ada)[0]["is_unknown"] is True
    watch("raw", "below", "10")
    assert [row["is_unknown"] for row in watched(ada) if row["grade"] == "raw"] == [False]


def test_a_watched_ten_is_told_in_the_currency_of_the_user(
    nami: str,
    ada: TestClient,  # noqa: F811
) -> None:
    set_rates(utcnow().date(), USD="1", ILS="4")
    ada.patch("/api/v1/me/preferences", json={"currency": "ILS"})
    look_up()
    assert found(ada, "nami parallel")[0]["ten"]["amount"] == "1600"
    body = {"product_id": nami, "grade": "10", "direction": "below", "amount": "1500"}
    assert ada.post(LIST, json=body).status_code == 204
    assert (watched(ada)[0]["now"]["amount"], check()) == ("1600", 0)
    ada.post(LIST, json=body | {"amount": "1700"})
    assert check() == 1


def test_a_watch_on_a_card_that_sells_all_day_long_goes_off(
    watch: Watch,
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    """R5-03: ten sales of one day were never sure, and nobody was told."""
    market.sales["10"] = [sold(400, 1) for _ in range(10)]
    watch("10", "below", "450")
    look_up()
    assert (watched(ada)[0]["now"]["is_sure"], check()) == (False, 0)
    market.counts = {"10": 1494}
    with session_scope() as session:
        session.execute(update(MarketCard).values(checked_at=utcnow() - timedelta(days=1)))
    look_up()
    assert (watched(ada)[0]["now"]["is_sure"], check()) == (True, 1)
