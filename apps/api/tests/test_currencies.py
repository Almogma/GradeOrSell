"""Exchange rates. All rates and prices here are invented."""

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text

from conftest import Register
from gradeorsell.core.db import session_scope
from gradeorsell.modules.currencies.models import ExchangeRate
from gradeorsell.modules.currencies.service import NO_RATES, Rates, latest, on_days
from gradeorsell.modules.currencies.sync import FIRST_DAY, sync
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.pricing.sale_values import Bucket, Summary
from gradeorsell.modules.pricing.sales import in_currency
from test_cards import URL, add, make_collection
from test_grading import SCENARIO
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401

FRIDAY = date(2026, 3, 6)
TODAY = Rates(FRIDAY, {"USD": Decimal("1.25"), "ILS": Decimal(5), "JPY": Decimal(200)})


@pytest.fixture(autouse=True)
def forget_rates(owner_engine: Engine) -> Iterator[None]:
    yield
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE exchange_rates"))


@pytest.fixture
def ada(register: Register) -> TestClient:
    browser = register("ada@example.com")
    assert browser.patch("/api/v1/me/preferences", json={"currency": "ILS"}).status_code == 200
    return browser


def set_rates(day: date, **per_euro: str) -> None:
    with session_scope() as session:
        session.add_all(
            ExchangeRate(rate_date=day, currency=code, per_euro=Decimal(rate))
            for code, rate in per_euro.items()
        )


def test_conversion_goes_through_the_euro() -> None:
    assert TODAY.convert(Decimal(10), "USD", "ILS") == Decimal(40)
    assert TODAY.convert(Decimal(10), "ILS", "USD") == Decimal("2.5")
    assert TODAY.convert(Decimal(10), "EUR", "JPY") == Decimal(2000)
    assert TODAY.convert(Decimal(1), "JPY", "EUR") == Decimal("0.005")


def test_a_missing_rate_is_not_one() -> None:
    assert TODAY.convert(Decimal(10), "GBP", "ILS") is None
    assert NO_RATES.convert(Decimal(10), "USD", "EUR") is None
    assert NO_RATES.convert(Decimal(10), "USD", "USD") == Decimal(10)


def test_a_weekend_uses_the_friday_before() -> None:
    set_rates(FRIDAY, USD="1.25")
    set_rates(FRIDAY + timedelta(days=3), USD="1.3")
    sunday, monday = FRIDAY + timedelta(days=2), FRIDAY + timedelta(days=3)
    with session_scope() as session:
        found = on_days(session, [sunday, monday, date(2020, 1, 1), FRIDAY + timedelta(days=40)])
        assert {day: rates.per_euro["USD"] for day, rates in found.items()} == {
            sunday: Decimal("1.25"),
            monday: Decimal("1.3"),
        }
        assert latest(session).day == monday
        assert on_days(session, []) == {}


def client(answer: object, asked: list[str] | None = None) -> PoliteClient:
    def handler(request: httpx2.Request) -> httpx2.Response:
        if asked is not None:
            asked.append(request.url.params["from"])
        body = answer if isinstance(answer, str) else json.dumps(answer)
        return httpx2.Response(200, text=body)

    return PoliteClient(
        "https://rates.test", pause=0, attempts=1, transport=httpx2.MockTransport(handler)
    )


def quote(day: str, code: str, rate: float) -> dict[str, Any]:
    return {"date": day, "base": "EUR", "quote": code, "rate": rate}


def test_a_sync_adds_what_is_new() -> None:
    asked: list[str] = []
    first = [quote("2026-03-05", "USD", 1.25), quote("2026-03-05", "ILS", 5)]
    with session_scope() as session:
        assert sync(session, client(first, asked)) == 2
        assert sync(session, client([*first, quote("2026-03-06", "USD", 1.1)], asked)) == 1
        assert sync(session, client([], asked)) == 0
        assert session.scalar(select(func.count()).select_from(ExchangeRate)) == 3
    assert asked == [str(FIRST_DAY), "2026-03-05", "2026-03-06"]


@pytest.mark.parametrize(
    "answer",
    [
        "<html>",
        {"error": "x"},
        [{"date": "2026-03-05"}],
        [quote("2026-03-05", "USD", 0)],
        [quote("2026-03-05", "XXX", 1)],
        [quote("2026-03-05", "USD", 1) | {"base": "USD"}],
        [quote("someday", "USD", 1)],
    ],
)
def test_strange_answers_are_refused(answer: object) -> None:
    with session_scope() as session, pytest.raises(SourceUnavailableError):
        sync(session, client(answer))


def test_sales_in_the_currency_itself_come_first() -> None:
    def summary(currency: str, value: str | None) -> Summary:
        bucket = Bucket("PSA", Decimal(10), None, currency)
        amount = None if value is None else Decimal(value)
        return Summary(bucket, amount, 3, Decimal(1), Decimal(9), FRIDAY)

    dollars, shekels = summary("USD", "10"), summary("ILS", "50")
    assert [item.value for item in in_currency([dollars, shekels], "ILS", TODAY)] == [Decimal(50)]
    assert [item.value for item in in_currency([dollars], "ILS", TODAY)] == [Decimal(40)]
    [found] = in_currency([dollars, summary("ILS", None)], "ILS", TODAY)
    assert (found.value, found.bucket.currency, found.high) == (Decimal(40), "ILS", Decimal(36))
    assert in_currency([dollars], "ILS", NO_RATES) == []


def test_everything_is_shown_in_the_currency_of_the_user(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    binder = make_collection(ada)
    # Bought when a dollar was 2 shekels. Today it is 4.
    set_rates(date(2026, 1, 5), USD="1", ILS="2")
    [card] = add(ada, binder, price="50", currency="USD", acquired_on="2026-01-06").json()

    set_rates(FRIDAY, USD="1.25", ILS="5")
    assert ada.get(f"{URL}/{card}").json()["estimate"]["amount"] == "400"
    price = ada.get(f"{URL}/{card}/price").json()
    assert (price["product"]["amount"], price["product"]["currency"]) == ("100", "USD")
    assert price["converted"] == {
        "amount": "400",
        "value": "400",
        "currency": "ILS",
        "rate_day": str(FRIDAY),
    }

    grading = ada.get(f"{URL}/{card}/grading").json()
    assert (grading["raw_value"], grading["estimate"]["amount"]) == ("400", "400")
    assert (grading["acquisition_cost"], grading["rate_day"]) == ("100", str(FRIDAY))
    dollars = ada.post(f"{URL}/{card}/grading/preview", json=SCENARIO).json()
    assert (dollars["acquisition_cost"], dollars["rate_day"]) == ("50", None)

    portfolio = ada.get("/api/v1/portfolio").json()
    assert portfolio["estimates"] == [{"currency": "USD", "amount": "100"}]
    assert (portfolio["currency"], portfolio["rate_day"]) == ("ILS", str(FRIDAY))
    assert (portfolio["estimate_total"], portfolio["invested_total"]) == ("400", "100")
    assert portfolio["by_collection"][0]["amount"] == "400"

    # Without a date the rate is not known, and a total without it would mislead.
    add(ada, binder, price="50", currency="USD")
    portfolio = ada.get("/api/v1/portfolio").json()
    assert (portfolio["estimate_total"], portfolio["invested_total"]) == ("800", None)


def test_without_rates_the_original_currency_stays(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    estimate = ada.get(f"{URL}/{card}").json()["estimate"]
    assert (estimate["amount"], estimate["currency"]) == ("100", "USD")
    assert ada.get(f"{URL}/{card}/price").json()["converted"] is None
    assert ada.get(f"{URL}/{card}/grading").json()["raw_value"] is None
    portfolio = ada.get("/api/v1/portfolio").json()
    assert (portfolio["estimate_total"], portfolio["rate_day"]) == (None, None)
