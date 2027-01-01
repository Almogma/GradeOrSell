"""Alerts about cards that became cheap enough to buy. Every price and card is invented."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.graded_sales import service as graded_sales
from gradeorsell.modules.pricing.models import PriceProduct
from test_cards import NAMI, add, make_collection
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_graded_sales import Source, sold, source  # noqa: F401
from test_notifications import ALERTS, Later, alerts, check, later  # noqa: F401
from test_pricing import PARALLEL, PLAIN, Sync, publish, usd  # noqa: F401
from test_worth_buying import ada, listed, market  # noqa: F401

Price = Callable[[str], None]


@pytest.fixture
def price(market: Source, publish: Sync) -> Price:  # noqa: F811
    """Of the raw parallel, whose PSA 10 sells for 400. It pays up to about 200."""
    released = utcnow().date() - timedelta(days=500)

    def run(dollars: str) -> None:
        publish(
            replace(PLAIN, quote=usd("4"), released_on=released),
            replace(PARALLEL, quote=usd(dollars), released_on=released),
        )

    return run


@pytest.fixture
def dear(price: Price, later: Later, ada: TestClient) -> None:  # noqa: F811
    """A week ago the card cost too much. Its sales are known."""
    price("300")
    later(8)
    collect.collect(get_redis())


def save(browser: TestClient, **settings: Any) -> None:
    assert browser.put(f"{ALERTS}/settings", json=settings).status_code == 200


@pytest.fixture
def cheap(price: Price, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """The price of today, with the sales asked about again when they were not yet."""

    def run(dollars: str) -> None:
        price(dollars)
        monkeypatch.setattr(collect, "ASK_AGAIN", timedelta(0))
        collect.collect(get_redis())

    return run


def test_a_card_that_falls_to_its_price_is_told_once(
    dear: None,
    cheap: Price,
    ada: TestClient,  # noqa: F811
) -> None:
    cheap("300")
    assert check() == 0
    cheap("100")
    assert (check(), check()) == (1, 0)
    [alert] = alerts(ada, kind="buy")
    [row] = listed(ada)["items"]
    assert alert["card"] is None
    told = alert["buy"]
    assert (told["name"], told["version"], told["number"]) == ("Nami", "Parallel", row["number"])
    assert (told["product_id"], told["before"], told["amount"]) == (row["id"], "300", "100")
    # The same numbers as on the page.
    assert (told["most"], told["gain"], told["wanted"]) == (row["most"], row["gain"], "0.5")
    assert told["average"] == row["average"]["rate"]
    assert Decimal(100) < Decimal(told["most"]) < Decimal(300)


def test_a_price_that_swings_is_not_told_again(
    dear: None,
    cheap: Price,
    later: Later,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    cheap("100")
    assert check() == 1
    assert len(alerts(ada, group="action")) == 1
    later(1)
    cheap("300")
    later(8)
    # An old price to buy asks for nothing any more.
    assert alerts(ada, group="action") == []
    assert len(alerts(ada, group="update")) == 1
    cheap("100")
    assert check() == 0
    # Who asks for more than before has not been told about that.
    save(ada, min_buy_gain="0.8")
    assert (check(), check()) == (1, 0)
    later(1)
    cheap("300")
    later(31)
    cheap("100")
    assert check() == 1


def test_a_raw_price_that_cannot_be_relied_on_is_no_reason_to_buy(
    dear: None,
    cheap: Price,
    ada: TestClient,  # noqa: F811
) -> None:
    cheap("100")
    with session_scope() as session:
        session.execute(update(PriceProduct).values(fault="standing"))
    assert listed(ada)["total"] == 0
    [row] = listed(ada, with_unsure="true")["items"]
    assert row["caution"] == "raw_price"
    assert check() == 0


def test_only_a_fall_is_told(
    price: Price,
    later: Later,  # noqa: F811
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    """The search finds hundreds of cards that have been at a good price all along."""
    price("110")
    later(8)
    price("100")
    collect.collect(get_redis())
    assert listed(ada)["total"] == 1
    assert check() == 0


@pytest.mark.parametrize("what", ["few_sales", "estimate"])
def test_a_price_that_is_not_sure_is_not_told(
    what: str,
    dear: None,
    cheap: Price,
    price: Price,
    market: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if what == "few_sales":
        market.sales["10"] = [sold(400, day) for day in range(1, 4)]
        cheap("100")
    else:
        collect.purge()
        monkeypatch.setattr(collect, "cards_to_ask", lambda _: [])
        cheap("100")
        assert listed(ada)["items"][0]["caution"] == "estimate"
    assert listed(ada, with_unsure="true")["total"] == 1
    assert check() == 0


def test_the_user_decides(
    dear: None,
    cheap: Price,
    ada: TestClient,  # noqa: F811
    settings: Settings,
) -> None:
    cheap("100")
    save(ada, buying=False)
    assert check() == 0
    save(ada, min_buy_gain="5")
    assert check() == 0
    for wrong in ("0.4", "5.1"):
        assert ada.put(f"{ALERTS}/settings", json={"min_buy_gain": wrong}).status_code == 422
    save(ada)
    settings.graded_sales = ""
    assert not graded_sales.is_on(settings)
    assert check() == 0
    settings.graded_sales = "assetra"
    assert check() == 1


def test_in_the_currency_of_the_user(
    dear: None,
    cheap: Price,
    ada: TestClient,  # noqa: F811
) -> None:
    assert ada.patch("/api/v1/me/preferences", json={"currency": "ILS"}).status_code == 200
    cheap("100")
    # Without an exchange rate nothing is told, and the other alerts do not stop.
    assert check() == 0
    set_rates(utcnow().date(), USD="1.25", ILS="4")
    assert check() == 1
    told = alerts(ada, kind="buy")[0]["buy"]
    assert (told["amount"], told["currency"]) == ("320", "ILS")


def test_a_card_that_is_here_already_is_told_too(
    dear: None,
    cheap: Price,
    ada: TestClient,  # noqa: F811
) -> None:
    add(ada, make_collection(ada), card=NAMI | {"artwork": "Parallel"})
    save(ada, prices=False)
    cheap("100")
    assert check() == 1
