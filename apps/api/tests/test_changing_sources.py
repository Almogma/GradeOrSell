"""One source of prices of raw cards takes over from another. All prices are invented."""

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from gradeorsell import cli
from gradeorsell.core.config import Settings
from gradeorsell.modules.marketplaces import registry
from gradeorsell.modules.pricing.comparing import describe, summarize
from gradeorsell.modules.pricing.sync import match_all_workspaces, sync
from test_cards import URL, add, make_collection
from test_pricing import (  # noqa: F401
    PARALLEL,
    PLAIN,
    InventedSource,
    Sync,
    ada,
    price_of,
    publish,
    usd,
)


class Other(InventedSource):
    key = "cardmarket"
    name = "The other"


OTHERS = [
    replace(PLAIN, external_id="x1", quote=usd("5")),
    replace(PARALLEL, external_id="x2", quote=usd("99")),
]


@pytest.fixture
def other(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry.PROVIDERS, "tcgcsv", lambda: InventedSource(PLAIN, PARALLEL))
    monkeypatch.setitem(registry.PROVIDERS, "cardmarket", lambda: Other(*OTHERS))


@pytest.mark.usefixtures("other")
def test_a_choice_at_each_source_is_kept(
    ada: TestClient,  # noqa: F811
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(PLAIN, PARALLEL)
    [card] = add(ada, make_collection(ada), {"artwork": "Alternate Art"}).json()

    def choose(name: str) -> None:
        found = next(item for item in price_of(ada, card)["candidates"] if item["name"] == name)
        ada.put(f"{URL}/{card}/price", json={"product_id": found["id"]})

    def now() -> tuple[str, str | None]:
        match_all_workspaces()
        price = price_of(ada, card)
        return price["status"], price["product"] and price["product"]["name"]

    choose("Nami (Parallel)")
    settings.price_providers = "cardmarket,tcgcsv"
    sync(Other(*OTHERS), "all")
    # While both are on, a choice stays where it was made.
    assert now() == ("confirmed", "Nami (Parallel)")
    settings.price_providers = "cardmarket"
    # Nobody has looked at this source yet.
    assert now() == ("review", None)
    ada.put(f"{URL}/{card}/price", json={"product_id": None})
    assert now() == ("none", None)

    settings.price_providers = "tcgcsv"
    assert now() == ("confirmed", "Nami (Parallel)")
    settings.price_providers = "cardmarket"
    assert now() == ("none", None)


@pytest.mark.usefixtures("other")
def test_a_source_is_compared_before_it_is_used(
    ada: TestClient,  # noqa: F811
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    publish(PLAIN)
    binder = make_collection(ada)
    [plain] = add(ada, binder).json()
    add(ada, binder, {"number": "OP01-099"})
    before = price_of(ada, plain)
    monkeypatch.setattr("sys.argv", ["gradeorsell", "compare-prices", "cardmarket"])
    cli.main()
    said = capsys.readouterr().out
    assert "2 owned printings" in said
    assert "1 have a price now, 1 would have one: 0 more and 0 fewer." in said
    assert "Its price is 2.00 of today's" in said
    assert "Nami" not in said
    match_all_workspaces()
    assert price_of(ada, plain) == before


def test_what_a_comparison_counts() -> None:
    one: Callable[[str], Decimal] = Decimal
    report = summarize(
        [
            (one("10"), one("11")),
            (one("10"), one("30")),
            (one("10"), one("9")),
            (one("10"), None),
            (None, one("10")),
            (None, None),
        ]
    )
    assert (report.printings, report.now, report.then) == (6, 4, 4)
    assert (report.lost, report.gained, report.both) == (1, 1, 3)
    assert (report.close, report.far, report.ratio) == (2, 1, Decimal("1.1"))
    assert describe(summarize([])) == "It covers none of the owned cards."
