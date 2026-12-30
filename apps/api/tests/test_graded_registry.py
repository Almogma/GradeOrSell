"""Another source of graded sales takes over. Every source, sale and price is invented."""

from collections.abc import Collection, Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Self

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.graded_sales import collect_medians, registry
from gradeorsell.modules.graded_sales.collect import collect
from gradeorsell.modules.graded_sales.source import (
    Allowance,
    ForSale,
    Known,
    KnownSet,
    Limits,
    Listed,
    Sold,
)
from gradeorsell.modules.pricing.graded_values import GradedValue, Medians
from test_cards import URL
from test_graded_sales import Source, ada, nami, recorded, source  # noqa: F401
from test_pricing import PLAIN, Sync, publish  # noqa: F401


class Newcomer:
    """Only what the contract asks for."""

    key = "newcomer"
    name = "The newcomer"
    limits = Limits(Allowance(20, 50), Allowance(5, 5), Allowance(5, 5))
    complete_since = date(2026, 1, 1)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *error: object) -> None: ...

    def search(self, words: str) -> list[Listed]:
        about = ("Nami", "ONE PIECE OP01-ROMANCE DAWN", "016", "Base")
        address = "https://example.com/nami"
        return [
            Listed("n-1", *about, "en", 9, address),
            Listed("n-2", *about[:3], "Alternate Art", "en", 9, address),
        ]

    @staticmethod
    def has_lists_of(game: str, language: str) -> bool:
        return False

    def sets(self, words: str, game: str, language: str) -> list[KnownSet]:
        return []

    def all_sets(self, game: str, language: str, page: int) -> tuple[list[KnownSet], bool]:
        return [], False

    def set_page(self, known: KnownSet, language: str, page: int) -> tuple[list[Listed], bool]:
        return [], False

    def tens_for_sale(self, game: str, language: str, page: int) -> tuple[list[ForSale], bool]:
        return [], False

    def about(self, entry: Listed) -> Known:
        assert entry.external_id == "n-1"
        days = [(utcnow() - timedelta(days=back)).date() for back in (5, 20)]
        amounts = 101, 111
        return Known(
            sold={
                "10": [
                    Sold(day, Decimal(amount), "USD", "eBay", f"https://example.com/{amount}")
                    for day, amount in zip(days, amounts, strict=True)
                ]
            },
            since={"10": min(days)},
        )


@pytest.fixture
def newcomer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry.SALES, Newcomer.key, Newcomer)


@pytest.mark.usefixtures("newcomer")
def test_another_source_takes_over(
    source: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    nami: str,  # noqa: F811
    settings: Settings,
) -> None:
    collect(get_redis())
    # A choice about the entries of the first source says nothing about those of the second.
    ada.put(f"{URL}/{nami}/graded-sales", json={"external_id": "8"})
    collect(get_redis())
    assert len(recorded(ada, nami)) == 4
    asked = len(source.asked)

    settings.graded_sales = "newcomer"
    assert (
        collect(
            get_redis(),
        )
        == "1 printings, 2 new sales"
    )
    assert len(source.asked) == asked
    result = ada.get(f"{URL}/{nami}/graded-sales").json()["result"]
    assert (result["source"], result["status"]) == ("The newcomer", "automatic")
    # Sales of the days that both know count once. Older ones stay.
    assert sorted(recorded(ada, nami)) == [
        ("10", "101", "newcomer"),
        ("10", "111", "newcomer"),
        ("10", "120", "assetra"),
        ("9", "40", "assetra"),
    ]
    assert collect(get_redis()) == "0 printings, 0 new sales"


@pytest.mark.usefixtures("newcomer")
def test_a_choice_counts_again_when_its_source_is_back(
    source: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    nami: str,  # noqa: F811
    settings: Settings,
) -> None:
    def result() -> tuple[str, str, str]:
        found = ada.get(f"{URL}/{nami}/graded-sales").json()["result"]
        return found["source"], found["status"], found["entry"]["external_id"]

    collect(get_redis())
    ada.put(f"{URL}/{nami}/graded-sales", json={"external_id": "8"})
    settings.graded_sales = "newcomer"
    collect(get_redis())
    assert result() == ("The newcomer", "automatic", "n-1")
    settings.graded_sales = "assetra"
    collect(get_redis())
    assert result() == ("Assetra", "confirmed", "8")


@pytest.mark.usefixtures("newcomer")
def test_the_first_that_is_on_is_used(settings: Settings) -> None:
    settings.graded_sales = ""
    assert registry.sales_source(settings) is None
    settings.graded_sales = "oneprice,newcomer,assetra"
    assert registry.sales_source(settings) is Newcomer
    assert registry.name_of("gone") == "gone"


class OtherMedians:
    key = "medians"
    name = "Other medians"
    game, language, currency = "one-piece", "en", "USD"
    per_call = 10
    calls_per_day = 5

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *error: object) -> None: ...

    def medians(self, product_ids: Collection[str]) -> dict[str, Medians]:
        ten = GradedValue(Decimal(10), Decimal(77), "USD", sales=9, days=30)
        return {product_id: Medians((ten,)) for product_id in product_ids}


@pytest.fixture
def forget(owner_engine: Engine) -> Iterator[None]:
    yield
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE graded_medians"))


@pytest.mark.usefixtures("forget", "nami")
def test_other_medians_take_over(
    monkeypatch: pytest.MonkeyPatch,
    ada: TestClient,  # noqa: F811
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(PLAIN)
    monkeypatch.setitem(registry.MEDIANS, "medians", OtherMedians)
    settings.graded_sales = "medians,oneprice"
    assert collect_medians.collect(get_redis()) == "1 cards, 1 with a price"
    [row] = ada.get("/api/v1/graded-prices").json()["items"]
    assert (row["prices"][0]["value"], row["prices"][0]["source"]) == ("77", "medians")
