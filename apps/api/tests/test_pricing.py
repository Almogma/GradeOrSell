from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.marketplaces.pictures import PLACE
from gradeorsell.modules.marketplaces.provider import (
    Catalog,
    ListedProduct,
    PastPrices,
    ProviderRights,
    Quote,
)
from gradeorsell.modules.pricing.history import Change, changes, fill
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.service import purge
from gradeorsell.modules.pricing.sync import match_all_workspaces, save, sync
from test_cards import NAMI, URL, add, make_collection


def usd(amount: str) -> Quote:
    return Quote(Decimal(amount), "USD", Decimal("1"))


PLAIN = ListedProduct(
    external_id="1:Normal",
    game="one-piece",
    kind="card",
    language="en",
    set_code="OP01",
    set_name="Romance Dawn",
    name="Nami",
    number="OP01-016",
    rarity="R",
    finish="Normal",
    url="https://example.com/1",
    quote=usd("2.50"),
)
PARALLEL = replace(PLAIN, external_id="2:Foil", name="Nami (Parallel)", quote=usd("90"))
BOX = replace(
    PLAIN,
    external_id="3:Normal",
    kind="sealed",
    name="Romance Dawn - Booster Box",
    number="",
    rarity="",
    quote=usd("400"),
)


class InventedSource:
    """Stands in for a real source. These prices are not real."""

    key = "tcgcsv"
    name = "Invented"
    rights = ProviderRights(may_show_to_others=False)
    is_near_mint = True
    is_low_for_ebay = False
    catalog: Catalog = "tcgplayer"

    def __init__(self, *products: ListedProduct) -> None:
        self._products = list(products)

    def covers(self, game: str, language: str) -> bool:
        return True

    def version(self) -> str:
        return "1"

    def parts(self) -> list[str]:
        return ["all"]

    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        yield self._products


Sync = Callable[..., None]


@pytest.fixture
def publish(settings: Settings, owner_engine: Engine) -> Iterator[Sync]:
    settings.price_providers = "tcgcsv"

    def run(*products: ListedProduct) -> None:
        sync(InventedSource(*products), "all")
        match_all_workspaces()

    yield run
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE price_products CASCADE"))


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def price_of(browser: TestClient, card_id: str) -> Any:
    response = browser.get(f"{URL}/{card_id}/price")
    assert response.status_code == 200, response.text
    return response.json()


def test_a_new_card_gets_its_estimate_at_once(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN, PARALLEL, BOX)
    binder = make_collection(ada)
    [card] = add(ada, binder).json()

    body = ada.get(f"{URL}/{card}").json()
    assert (body["estimate"]["amount"], body["estimate"]["currency"]) == ("2.5", "USD")
    price = price_of(ada, card)
    assert (price["status"], price["product"]["name"]) == ("automatic", "Nami")
    assert [point["amount"] for point in price["history"]] == ["2.5"]
    assert {item["name"] for item in price["candidates"]} == {"Nami", "Nami (Parallel)"}


def picture(number: int) -> str:
    return f"{PLACE}{number}_200w.jpg"


def test_cards_and_sealed_products_come_with_a_picture(ada: TestClient, publish: Sync) -> None:
    publish(replace(PLAIN, picture_url=picture(1)), replace(PARALLEL, picture_url=picture(2)))
    binder = make_collection(ada)
    [card] = add(ada, binder).json()
    add(ada, binder, grading_company="PSA", grade="10")
    for item in ada.get(URL).json()["items"]:
        assert item["picture"] == {
            "small_url": picture(1),
            "large_url": f"{PLACE}1_in_1000x1000.jpg",
            "likeness": "same",
            # The source lists pictures that it does not have.
            "similar_url": picture(2),
        }
    assert ada.get(f"{URL}/{card}").json()["picture"]["likeness"] == "same"

    [other] = add(ada, binder, {"language": "ja", "artwork": "Parallel"}).json()
    shown = ada.get(f"{URL}/{other}").json()["picture"]
    assert (shown["small_url"], shown["likeness"]) == (picture(2), "translation")


def test_a_card_that_is_none_of_the_products_gets_no_picture(
    ada: TestClient, publish: Sync
) -> None:
    publish(replace(PLAIN, picture_url=picture(1)))
    [card] = add(ada, make_collection(ada)).json()
    assert ada.put(f"{URL}/{card}/price", json={"product_id": None}).status_code == 200
    assert ada.get(f"{URL}/{card}").json()["picture"] is None


def test_a_source_that_is_off_gives_no_pictures(
    ada: TestClient, publish: Sync, settings: Settings
) -> None:
    publish(replace(PLAIN, picture_url=picture(1)))
    [card] = add(ada, make_collection(ada)).json()
    settings.price_providers = ""
    assert ada.get(f"{URL}/{card}").json()["picture"] is None


def test_a_later_sync_matches_cards_that_were_there_before(ada: TestClient, publish: Sync) -> None:
    publish()
    [card] = add(ada, make_collection(ada)).json()
    assert ada.get(f"{URL}/{card}").json()["estimate"] is None
    assert price_of(ada, card)["status"] == "none"
    publish(PLAIN)
    assert price_of(ada, card)["status"] == "automatic"


def test_a_graded_copy_never_gets_the_ungraded_estimate(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN)
    binder = make_collection(ada)
    add(ada, binder)
    add(ada, binder, grading_company="PSA", grade="10")
    found = {item["copy_info"]["grade"]: item["estimate"] for item in ada.get(URL).json()["items"]}
    assert found["10"] is None
    assert found[None]["amount"] == "2.5"

    summary = ada.get("/api/v1/portfolio").json()
    assert (summary["copies"], summary["raw"], summary["graded"]) == (2, 1, 1)
    assert summary["priced"] == 1
    assert summary["estimates"] == [{"currency": "USD", "amount": "2.5"}]


def test_history_keeps_changes_only(publish: Sync) -> None:
    publish(PLAIN)
    publish(PLAIN)
    publish(replace(PLAIN, quote=usd("3")))
    publish(replace(PLAIN, quote=None))
    with session_scope() as session:
        amounts = session.scalars(
            select(PriceSnapshot.amount).order_by(PriceSnapshot.observed_at)
        ).all()
        assert amounts == [Decimal("2.5"), Decimal(3), None]
        assert session.scalar(select(PriceProduct.amount)) is None


def test_a_person_decides_and_a_sync_does_not_undo_it(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN, PARALLEL)
    [card] = add(ada, make_collection(ada), {"artwork": "Alternate Art"}).json()
    price = price_of(ada, card)
    assert (price["status"], price["product"]) == ("review", None)
    assert ada.get(URL, params={"price": "review"}).json()["total"] == 1

    chosen = next(item for item in price["candidates"] if "Parallel" in item["name"])
    url = f"{URL}/{card}/price"
    assert ada.put(url, json={"product_id": chosen["id"]}).json()["status"] == "confirmed"
    publish(PLAIN, PARALLEL)
    assert price_of(ada, card)["product"]["id"] == chosen["id"]

    rejected = ada.put(url, json={"product_id": None}).json()
    assert (rejected["status"], rejected["product"]) == ("none", None)
    publish(PLAIN, PARALLEL)
    assert price_of(ada, card)["status"] == "none"
    assert ada.get(URL, params={"price": "missing"}).json()["total"] == 1


def test_a_product_in_another_language_cannot_be_chosen(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN)
    [english, japanese] = [
        add(ada, make_collection(ada, name), {"language": language}).json()[0]
        for name, language in (("A", "en"), ("B", "ja"))
    ]
    assert price_of(ada, japanese) == {
        "source": "TCGplayer market price (TCGCSV)",
        "is_near_mint": True,
        "status": "none",
        "product": None,
        "converted": None,
        "history": [],
        "changes": [],
        "analysis": None,
        "sold": None,
        "candidates": [],
    }
    product = price_of(ada, english)["product"]["id"]
    response = ada.put(f"{URL}/{japanese}/price", json={"product_id": product})
    assert response.json()["error"]["code"] == "wrong_product"


def test_choices_are_private(register: Register, publish: Sync) -> None:
    publish(PLAIN)
    ada, bob = register("ada@example.com"), register("bob@example.com")
    [hers] = add(ada, make_collection(ada)).json()
    [his] = add(bob, make_collection(bob)).json()
    ada.put(f"{URL}/{hers}/price", json={"product_id": None})
    assert price_of(bob, his)["status"] == "automatic"
    assert bob.get(f"{URL}/{hers}/price").status_code == 404
    assert bob.put(f"{URL}/{hers}/price", json={"product_id": None}).status_code == 404


def test_value_sorts_known_before_unknown(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN, PARALLEL, BOX)
    binder = make_collection(ada)
    add(ada, binder, {"number": "OP01-001", "name": "Zoro"})
    add(ada, binder)
    add(ada, binder, {"kind": "sealed", "number": "", "rarity": "", "name": BOX.name})
    items = ada.get(URL, params={"sort": "value", "descending": True}).json()["items"]
    assert [item["card"]["name"] for item in items] == [BOX.name, "Nami", "Zoro"]


def test_portfolio_counts_what_it_does_not_know(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN, BOX)
    binder, spares = make_collection(ada), make_collection(ada, "Spares")
    add(ada, binder, quantity=2, price="1.50", expenses="0.50", currency="USD")
    add(ada, binder, {"kind": "sealed", "number": "", "rarity": "", "name": BOX.name})
    add(ada, spares, {"number": "OP01-001", "name": "Zoro"}, price="10", currency="ILS")

    whole = ada.get("/api/v1/portfolio").json()
    assert whole["estimates"] == [{"currency": "USD", "amount": "405"}]
    assert {item["currency"]: item["amount"] for item in whole["invested"]} == {
        "USD": "4",
        "ILS": "10",
    }
    assert (whole["copies"], whole["priced"], whole["without_cost"]) == (4, 3, 1)
    assert [(item["name"], item["copies"], item["amount"]) for item in whole["by_collection"]] == [
        ("Binder", 3, "405"),
        ("Spares", 1, "0"),
    ]
    part = ada.get("/api/v1/portfolio", params={"collection": spares}).json()
    assert (part["copies"], part["priced"], part["estimates"]) == (1, 0, [])


def test_an_empty_portfolio(ada: TestClient) -> None:
    body = ada.get("/api/v1/portfolio").json()
    assert (body["copies"], body["estimates"], body["source"]) == (0, [], None)


def test_turning_a_source_off_hides_its_prices(
    ada: TestClient, publish: Sync, settings: Settings
) -> None:
    publish(PLAIN)
    [card] = add(ada, make_collection(ada)).json()
    settings.price_providers = ""
    assert ada.get(f"{URL}/{card}").json()["estimate"] is None
    assert price_of(ada, card)["source"] is None
    response = ada.put(f"{URL}/{card}/price", json={"product_id": None})
    assert response.json()["error"]["code"] == "no_price_source"


def test_purge_removes_everything_from_a_source(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN)
    [card] = add(ada, make_collection(ada)).json()
    with session_scope() as session:
        assert purge(session, "tcgcsv") == 1
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(PriceSnapshot)) == 0
    assert price_of(ada, card)["product"] is None


def test_observed_time_is_when_we_saw_it(publish: Sync) -> None:
    before = datetime.now(UTC)
    publish(PLAIN)
    with session_scope() as session:
        observed = session.scalar(select(PriceSnapshot.observed_at))
    assert observed is not None
    assert before <= observed <= datetime.now(UTC)
    assert NAMI["number"] == PLAIN.number


NOW = datetime.now(UTC)


def snapshot(days_ago: int, amount: str | None) -> PriceSnapshot:
    return PriceSnapshot(
        observed_at=NOW - timedelta(days=days_ago), amount=amount and Decimal(amount)
    )


def test_changes_compare_with_the_price_that_was_valid_then() -> None:
    history = [snapshot(100, "10"), snapshot(40, "8"), snapshot(3, "12")]
    assert changes(history, Decimal(12), NOW) == [
        Change(7, Decimal(8), Decimal("0.5")),
        Change(30, Decimal(8), Decimal("0.5")),
        Change(90, Decimal(10), Decimal("0.2")),
    ]
    assert changes(history, None, NOW) == []
    assert changes([snapshot(10, None)], Decimal(12), NOW) == []


class WithArchive(InventedSource):
    def __init__(self, *products: ListedProduct, past: dict[int, str | None]) -> None:
        super().__init__(*products)
        self.past = past
        self.asked: list[int] = []

    def past_days(self, today: date) -> list[date]:
        return [today - timedelta(days=days) for days in self.past]

    def past_prices(self, day: date) -> PastPrices | None:
        days = (datetime.now(UTC).date() - day).days
        self.asked.append(days)
        if (amount := self.past[days]) is None:
            return None
        observed = datetime.now(UTC) - timedelta(days=days)
        return PastPrices(observed, {PLAIN.external_id: usd(amount), "unknown:Normal": usd("1")})


def test_past_prices_are_filled_in_once(ada: TestClient, publish: Sync) -> None:
    publish(PLAIN)
    [card] = add(ada, make_collection(ada)).json()
    source = WithArchive(PLAIN, past={400: "1", 100: "2", 60: "2", 40: None, 20: "2.5"})
    assert fill(source, limit=3) == 3
    # The latest days come first, so no old price stands in for one that is not here yet.
    changes_so_far = price_of(ada, card)["changes"]
    assert [(item["days"], item["fraction"]) for item in changes_so_far] == [
        (7, "0"),
        (30, "0.25"),
    ]
    assert fill(source, limit=10) == 2
    assert fill(source, limit=10) == 0
    assert source.asked == [20, 40, 60, 100, 400]

    price = price_of(ada, card)
    assert price["analysis"]["confidence"] == {"level": "high", "doubts": []}
    assert [(item["days"], item["low"], item["high"]) for item in price["analysis"]["ranges"]] == [
        (90, "2", "2.5"),
        (365, "1", "2.5"),
    ]
    # The price did not change after 100 days, so 60 days ago has no row of its own.
    assert [point["amount"] for point in price["history"]] == ["1", "2", "2.5", "2.5"]
    assert [(item["days"], item["fraction"]) for item in price["changes"]] == [
        (7, "0"),
        (30, "0.25"),
        (90, "0.25"),
        (180, "1.5"),
        (365, "1.5"),
    ]


class Damaged(WithArchive):
    def past_prices(self, day: date) -> PastPrices | None:
        found = super().past_prices(day)
        if self.asked[-1] == 20:
            raise OSError("not an archive")
        return found


def test_one_damaged_file_does_not_keep_earlier_days_away(publish: Sync) -> None:
    """AR-07"""
    publish(PLAIN)
    source = Damaged(PLAIN, past={60: "2", 40: "2.2", 20: "2.5"})
    assert fill(source, limit=2) == 1
    assert source.asked == [20, 40]
    assert fill(source, limit=2) == 1
    assert source.asked == [20, 40, 20, 60]
    for _ in range(3):
        with pytest.raises(OSError, match="not an archive"):
            fill(source, limit=2)
    # After five times nobody asks for it again.
    assert fill(source, limit=2) == 0
    assert source.asked.count(20) == 5


def test_past_prices_come_back_after_a_purge(publish: Sync) -> None:
    source = WithArchive(PLAIN, past={20: "2"})
    publish(PLAIN)
    fill(source, limit=10)
    with session_scope() as session:
        purge(session, "tcgcsv")
    publish(PLAIN)
    assert fill(source, limit=10) == 1


def test_a_source_without_an_archive_is_left_alone() -> None:
    assert fill(InventedSource(PLAIN), limit=10) == 0


def test_each_language_has_its_own_source(
    ada: TestClient, publish: Sync, settings: Settings
) -> None:
    settings.price_providers = "tcgcsv,cardmarket"
    publish(PLAIN)
    japanese = replace(
        PLAIN,
        external_id="77",
        language="ja",
        finish="",
        quote=Quote(Decimal(4), "EUR"),
    )
    with session_scope() as session:
        save(session, "cardmarket", [japanese], seen_at=utcnow())
    binder = make_collection(ada)
    [english] = add(ada, binder).json()
    [other] = add(ada, binder, {"language": "ja"}).json()
    assert price_of(ada, english)["product"]["amount"] == "2.5"
    found = price_of(ada, other)
    assert (found["source"], found["product"]["amount"]) == ("Cardmarket price trend", "4")
    match_all_workspaces()
    assert ada.get("/api/v1/portfolio").json()["priced"] == 2

    settings.price_providers = "tcgcsv"
    assert price_of(ada, other)["product"] is None
    assert ada.get("/api/v1/portfolio").json()["priced"] == 1


def test_a_choice_in_a_source_that_is_off_is_replaced(
    ada: TestClient, publish: Sync, settings: Settings
) -> None:
    settings.price_providers = "cardmarket"
    [card] = add(ada, make_collection(ada), {"language": "ja"}).json()
    assert ada.put(f"{URL}/{card}/price", json={"product_id": None}).status_code == 200
    settings.price_providers = "tcgcsv"
    publish(replace(PLAIN, language="ja"))
    assert price_of(ada, card)["status"] == "automatic"


def test_a_sealed_product_with_another_name_is_offered(ada: TestClient, publish: Sync) -> None:
    box = replace(
        PLAIN, external_id="77:Normal", kind="sealed", number="", name="Dawn - Booster Box"
    )
    publish(box, replace(box, external_id="78:Normal", name="Something Else"))
    binder = make_collection(ada)
    ours = {"kind": "sealed", "number": "", "finish": "", "rarity": "", "artwork": "Standard"}
    [card_id] = add(ada, binder, ours | {"name": "XY Dawn Booster Box"}).json()
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert (price["status"], price["product"]) == ("review", None)
    assert [item["name"] for item in price["candidates"]] == ["Dawn - Booster Box"]
    [same] = add(ada, binder, ours | {"name": "Booster Box Dawn"}).json()
    assert ada.get(f"{URL}/{same}/price").json()["status"] == "automatic"


def test_a_number_without_the_size_of_the_set_is_found_in_its_set(
    ada: TestClient, publish: Sync
) -> None:
    listed = replace(PLAIN, external_id="79:Normal", number="53/181")
    publish(listed)
    binder = make_collection(ada)
    [card_id] = add(ada, binder, {"number": "53"}).json()
    assert ada.get(f"{URL}/{card_id}/price").json()["status"] == "automatic"
    [other] = add(ada, binder, {"number": "53", "set_code": "OP09", "set_name": "Later"}).json()
    assert ada.get(f"{URL}/{other}/price").json()["status"] == "none"


def test_a_card_without_a_number_is_found_by_its_remark(ada: TestClient, publish: Sync) -> None:
    koby, plain = (
        replace(PLAIN, external_id=f"{n}:Foil", number="", name=name, finish="Foil")
        for n, name in enumerate(["DON!! Card (Koby)", "DON!! Card"], 80)
    )
    publish(koby, plain)
    don = {"number": "", "name": "DON!! Card", "finish": "Foil"}
    [card_id] = add(ada, make_collection(ada), don | {"detail": "Koby"}).json()
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert price["status"] == "automatic"
    assert price["product"]["name"] == "DON!! Card (Koby)"


def test_a_set_code_of_one_language_decides_the_language(ada: TestClient, publish: Sync) -> None:
    listed = replace(
        PLAIN,
        external_id="85:Normal",
        language="ja",
        set_code="M6a",
        set_name="M6a: Expansion Celebration",
        number="131/103",
    )
    publish(listed)
    binder = make_collection(ada)
    card = {"number": "131/103", "set_code": ""}
    [card_id] = add(ada, binder, card | {"set_name": "M6a: Celebration"}).json()
    assert ada.get(f"{URL}/{card_id}/price").json()["status"] == "automatic"
    [other] = add(ada, binder, card | {"set_name": "M6a: Another Set"}).json()
    assert ada.get(f"{URL}/{other}/price").json()["status"] == "none"
