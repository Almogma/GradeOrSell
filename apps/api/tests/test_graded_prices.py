"""What top grades sell for: which value counts, and the list that shows it. All invented."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.money import plain
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.catalog.models import CardVariant
from gradeorsell.modules.graded_sales import (
    collect,
    collect_medians,
    oneprice,
    service,
    set_lists,
)
from gradeorsell.modules.graded_sales.collect import purge
from gradeorsell.modules.graded_sales.registry import check_graded_sources
from gradeorsell.modules.graded_sales.source import Listed
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.graded_values import GradedValue, choose
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.pricing.sale_values import Bucket, Summary, summarize
from test_cards import NAMI, URL, add, make_collection
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import sale

TODAY = date(2026, 1, 31)
TEN, NINE = Decimal(10), Decimal(9)


def given(value: str, grade: Decimal = TEN) -> GradedValue:
    return GradedValue(grade, Decimal(value), "USD", sales=5, days=30, source="oneprice")


def own(prices: list[int], days_ago: int, grade: Decimal = TEN) -> list[Summary]:
    bucket = Bucket("PSA", grade, None, "USD")
    sold_on = TODAY - timedelta(days=days_ago)
    return summarize([(bucket, sold_on, Decimal(price)) for price in prices], TODAY)


def test_enough_new_sales_count_alone() -> None:
    bucket = Bucket("PSA", TEN, None, "USD")
    old = [(bucket, TODAY - timedelta(days=200), Decimal(500)) for _ in range(9)]
    new = [(bucket, TODAY - timedelta(days=n), Decimal(100)) for n in (1, 2, 90)]
    [quarter] = summarize([*old, *new], TODAY)
    assert (quarter.value, quarter.recent, quarter.days) == (Decimal(100), 3, 90)
    [year] = summarize([*old, *new[:2]], TODAY)
    assert (year.value, year.recent, year.days) == (Decimal(500), 11, 365)


@pytest.mark.parametrize(
    ("ours", "theirs", "raw", "expected"),
    [
        (own([70, 70, 70], 5), [given("60")], None, ("70", "")),
        # Theirs are newer than ours.
        (own([70, 70, 70], 200), [given("60")], None, ("60", "oneprice")),
        (own([70, 70, 70], 200), [], None, ("70", "")),
        (own([70, 70], 5), [given("60")], None, ("60", "oneprice")),
        (own([70, 70], 5), [], None, None),
        # A 9 above a 10, or a 10 below the raw card: something is another card.
        ([], [given("60"), given("61", NINE)], None, None),
        ([], [given("60"), given("60", NINE)], None, ("60", "oneprice")),
        ([], [given("59")], "100", None),
        ([], [given("60")], "100", ("60", "oneprice")),
    ],
)
def test_which_value_counts(
    ours: list[Summary],
    theirs: list[GradedValue],
    raw: str | None,
    expected: tuple[str, str] | None,
) -> None:
    found = choose(ours, theirs, None if raw is None else Decimal(raw)).get(TEN)
    assert (found and (plain(found.value), found.source)) == expected


class Medians:
    """Answers like OnePrice."""

    def __init__(self) -> None:
        self.asked: list[list[str]] = []
        self.refusal: httpx2.Response | None = None
        self.prices: dict[str, Any] = {
            "ungraded": {"price": 2, "sales": 70, "days": 90},
            "PSA 10": {"price": 300, "sales": 12, "days": 30},
            "PSA 9": {"price": 140.5, "sales": 3, "days": 180},
            "PSA 8": {"price": 10, "sales": 9, "days": 90},
        }

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        ids = request.url.params["ids"].split(",")
        self.asked.append(ids)
        if self.refusal:
            return self.refusal
        known = [{"id": 1, "prices": self.prices}] if "1" in ids else []
        return httpx2.Response(200, json={"cards": known})


@pytest.fixture
def source(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, owner_engine: Engine
) -> Iterator[Medians]:
    answers = Medians()

    def pretend(url: str, *, pause: float, attempts: int) -> PoliteClient:
        return PoliteClient(url, pause=0, attempts=1, transport=httpx2.MockTransport(answers))

    monkeypatch.setattr(oneprice, "PoliteClient", pretend)
    settings.graded_sales = "assetra, oneprice"
    yield answers
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE graded_medians"))


def test_a_median_with_many_decimals_does_not_stop_the_list(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    source.prices["PSA 10"] = {"price": 199.98999999999998, "sales": 12, "days": 30}
    publish(PLAIN)
    add(ada, make_collection(ada))
    collect_medians.collect(get_redis())
    [row] = prices(ada)["items"]
    assert row["prices"][0]["value"] == "199.99"


@pytest.fixture
def ada(register: Register) -> TestClient:
    browser = register("ada@example.com")
    browser.put("/api/v1/grading-costs", json=USUAL)
    return browser


def prices(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/graded-prices", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_medians_fill_the_list_by_themselves(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    settings: Settings,
) -> None:
    publish(PLAIN, replace(PLAIN, external_id="2:Foil", number="OP01-017", finish="Foil"))
    binder = make_collection(ada)
    [plain] = add(ada, binder).json()
    [other_card] = add(ada, binder, NAMI | {"number": "OP01-017"}).json()
    [row, other] = sorted(prices(ada)["items"], key=lambda item: item["card"]["id"] != plain)
    assert (row["state"], row["why"]) == ("unknown", "not_checked")
    assert other["card"]["id"] == other_card

    assert collect_medians.collect(get_redis()) == "2 cards, 1 with a price"
    assert sorted(source.asked[0]) == ["1", "2"]
    body = prices(ada)
    # Dear, and no second source has said anything yet.
    assert body["counts"] == {"may_pay": 1, "unknown": 1}
    row = body["items"][0]
    assert (row["card"]["id"], row["state"], row["why"]) == (plain, "may_pay", None)
    [ten, nine] = row["prices"]
    assert (ten["grade"], ten["value"], ten["sales"], ten["days"]) == ("10", "300", 12, 30)
    assert (nine["value"], nine["source"]) == ("140.5", "oneprice")
    # Three sales in half a year are a hint, not a reason to grade.
    assert nine["confidence"]["doubts"] == ["few_sales", "long_period", "one_source"]
    assert ten["confidence"]["doubts"] == ["one_source"]
    assert Decimal(ten["versus_raw"]) > Decimal(nine["versus_raw"]) > 0
    # The advice and the calculation of the card use the same.
    [graded, _] = ada.get(f"{URL}/{plain}/grading").json()["graded"]
    assert (graded["value"], graded["source"]) == ("300", "oneprice")
    assert ada.get(f"{URL}/{plain}/advice").json()["advice"]["top_value"] == "300"
    # They are no sales of ours.
    assert ada.get(f"{URL}/{plain}/sales").json()["items"] == []

    # Asked, also the one without an answer. Not again before some days.
    assert collect_medians.collect(get_redis()) == "0 cards, 0 with a price"
    assert len(source.asked) == 1

    settings.graded_sales = "assetra"
    assert prices(ada)["counts"] == {"unknown": 2}
    settings.graded_sales = "oneprice"
    assert prices(ada)["counts"] == {"may_pay": 1, "unknown": 1}
    purge()
    assert prices(ada)["counts"] == {"unknown": 2}


def test_cards_that_nobody_owns_are_asked_about_after_those_of_users(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    others = (
        replace(PLAIN, external_id=f"{n}:Foil", number=f"OP01-05{n}", finish="Foil")
        for n in (7, 8, 9)
    )
    publish(PLAIN, *others)
    add(ada, make_collection(ada))
    with session_scope() as session:
        found = {item.external_id: item.id for item in session.scalars(select(PriceProduct))}
    wanted = [found["9:Foil"], found["1:Normal"], found["7:Foil"]]
    monkeypatch.setattr(oneprice.OnePrice, "per_call", 2)
    assert collect_medians.collect(get_redis(), wanted) == "3 cards, 1 with a price"
    assert source.asked == [["1", "9"], ["7"]]


def list_the_set(*varieties: str) -> None:
    """What the list of the set says of the only card, and what follows from it."""
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
        bind_workspace(session, workspace_id)
        card = session.scalars(select(CardVariant)).one()
        entries = tuple(
            Listed(
                external_id=variety,
                title="Nami",
                set_name="Romance Dawn",
                number="016",
                variety=variety,
                language="en",
                sales=9,
                url="https://assetra.co/comps/x",
            )
            for variety in varieties
        )
        own_set = service.own_set(card)
        set_lists.store(session, "assetra", own_set, set_lists.Found("rd", entries), utcnow())
    collect._decide(workspace_id)


def test_a_median_of_two_prints_is_not_sure(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN)
    [card_id] = add(ada, make_collection(ada)).json()
    collect_medians.collect(get_redis())

    def doubts_with(*varieties: str) -> list[str]:
        list_the_set(*varieties)
        [row] = prices(ada)["items"]
        doubts: list[str] = row["prices"][0]["confidence"]["doubts"]
        return doubts

    assert doubts_with("", "Errata") == ["two_prints", "one_source"]
    assert prices(ada)["counts"] == {"may_pay": 1}
    [graded, _] = ada.get(f"{URL}/{card_id}/grading").json()["graded"]
    assert graded["confidence"]["doubts"] == ["two_prints", "one_source"]
    # The corrected print of another artwork says nothing about this one.
    assert doubts_with("", "Alternate Art-Errata") == ["one_source"]


def test_a_median_of_two_prints_ends_when_the_owner_names_the_print(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN)
    [card_id] = add(ada, make_collection(ada)).json()
    collect_medians.collect(get_redis())
    list_the_set("", "Errata")
    assert prices(ada)["counts"] == {"may_pay": 1}

    address = f"{URL}/{card_id}/graded-sales"
    assert ada.put(address, json={"external_id": "Errata"}).status_code == 200
    assert ada.get(f"{URL}/{card_id}/grading").json()["graded"] == []
    assert ada.get(f"{URL}/{card_id}/advice").json()["advice"]["top_value"] is None
    assert prices(ada)["counts"] == {"unknown": 1}
    # The sales of that print count.
    for amount in ("90", "100", "110"):
        assert ada.post(f"{URL}/{card_id}/sales", json=sale(amount)).is_success
    [graded] = ada.get(f"{URL}/{card_id}/grading").json()["graded"]
    assert (graded["value"], graded["source"]) == ("100", "")
    # Neither of them: then nobody knows, as before.
    assert ada.put(address, json={"external_id": None}).status_code == 200
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
        bind_workspace(session, workspace_id)
        assert session.scalars(select(PriceMatch.is_print_known)).all() == [False]


def test_a_median_that_another_source_denies_is_not_sure(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN)
    add(ada, make_collection(ada))
    collect_medians.collect(get_redis())
    [price, _] = prices(ada)["items"][0]["prices"]
    ten = Decimal(price["value"])

    def doubts_against(estimate: str) -> list[str]:
        with session_scope() as session:
            [workspace_id] = workspace_ids(session)
            bind_workspace(session, workspace_id)
            card = session.scalars(select(CardVariant)).one()
            entry = Listed(
                external_id="1",
                title="Nami",
                set_name="Romance Dawn",
                number="016",
                variety="",
                language="en",
                sales=9,
                url="https://assetra.co/comps/x",
                ten_estimate=estimate,
            )
            found = set_lists.Found("rd", (entry,))
            set_lists.store(session, "assetra", service.own_set(card), found, utcnow())
        collect._decide(workspace_id)
        [again, _] = prices(ada)["items"][0]["prices"]
        doubts: list[str] = again["confidence"]["doubts"]
        return doubts

    assert "sources_differ" in doubts_against(str(ten / Decimal("1.2")))
    assert "sources_differ" in doubts_against(str(ten * Decimal("1.2")))
    # Two that agree are enough.
    assert doubts_against(str(ten / Decimal("1.1"))) == []
    # It says nothing, and the card is dear.
    assert doubts_against("") == ["one_source"]
    source.prices["PSA 10"] = {"price": 49, "sales": 12, "days": 30}
    source.prices["PSA 9"] = {"price": 20, "sales": 12, "days": 30}
    with session_scope() as session:
        session.execute(text("UPDATE graded_medians SET seen_at = seen_at - interval '30 days'"))
    collect_medians.collect(get_redis())
    assert doubts_against("") == []


def test_an_estimate_far_above_the_sales_is_not_sure(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card_id] = add(ada, make_collection(ada)).json()
    source.prices = {
        "ungraded": {"price": 83, "sales": 5, "days": 90},
        # Not enough to earn back what grading costs.
        "PSA 10": {"price": 101, "sales": 21, "days": 30},
    }
    collect_medians.collect(get_redis())
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert (price["sold"]["value"], price["sold"]["sales"]) == ("83", 5)
    assert (price["product"]["amount"], price["product"]["value"]) == ("100", "83")
    assert "above_sales" in price["analysis"]["confidence"]["doubts"]
    advice = ada.get(f"{URL}/{card_id}/advice").json()
    [reason] = [item for item in advice["advice"]["reasons"] if item["code"] == "counted_by_sales"]
    assert (reason["amount"], advice["raw_value"]) == ("83", "83")
    assert advice["advice"]["category"] == "sell_raw"
    assert ada.get(URL).json()["items"][0]["estimate"]["amount"] == "83"
    assert ada.get("/api/v1/portfolio").json()["estimate_total"] == "83"
    # Earlier prices count for the same part, so the line of the value has no step.
    with owner_engine.begin() as connection:
        connection.execute(
            text("UPDATE price_snapshots SET observed_at = observed_at - interval '100 days'")
        )
    trend = ada.get("/api/v1/portfolio/history", params={"days": 90}).json()
    assert {round(float(point["amount"]), 6) for point in trend["points"]} == {83}
    # More than twice the sales: one of them is of another card.
    publish(replace(PLAIN, quote=usd("170")))
    assert ada.get("/api/v1/portfolio").json()["estimate_total"] == "170"
    assert ada.get(f"{URL}/{card_id}/advice").json()["advice"]["category"] != "sell_raw"
    # A new round of prices does not forget the sales.
    publish(replace(PLAIN, quote=usd("120")))
    assert ada.get("/api/v1/portfolio").json()["estimate_total"] == "83"

    # The usual distance between two sources.
    publish(replace(PLAIN, quote=usd("95")))
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert "above_sales" not in price["analysis"]["confidence"]["doubts"]
    advice = ada.get(f"{URL}/{card_id}/advice").json()["advice"]
    assert advice["category"] == "sell_raw"

    # The source counts the foil and the plain one together, so its median says nothing.
    publish(PLAIN, replace(PLAIN, external_id="1:Foil", finish="Foil", quote=usd("900")))
    with session_scope() as session:
        medians.count_sales(session, utcnow())
        assert not session.scalars(select(PriceProduct.sold).where(PriceProduct.sold > 0)).all()
    assert ada.get(f"{URL}/{card_id}/price").json()["sold"] is None


def test_sales_that_may_be_of_another_print_do_not_count(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card_id] = add(ada, make_collection(ada)).json()
    source.prices = {"ungraded": {"price": 40, "sales": 5, "days": 90}}
    collect_medians.collect(get_redis())
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE graded_medians SET mixes_prints = true"))
    with session_scope() as session:
        medians.count_sales(session, utcnow())
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert price["product"]["value"] == "100"
    assert "above_sales" in price["analysis"]["confidence"]["doubts"]
    assert ada.get("/api/v1/portfolio").json()["estimate_total"] == "100"

    # Sales of long ago say nothing about now.
    with session_scope() as session:
        medians.count_sales(session, utcnow() + timedelta(days=40))
    price = ada.get(f"{URL}/{card_id}/price").json()
    assert "above_sales" not in price["analysis"]["confidence"]["doubts"]


def test_what_was_kept_without_raw_sales_is_asked_for_again(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    publish(PLAIN)
    add(ada, make_collection(ada))
    collect_medians.collect(get_redis())
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE graded_medians SET ungraded = NULL"))
    assert collect_medians.collect(get_redis()) == "1 cards, 1 with a price"
    assert collect_medians.collect(get_redis()) == "0 cards, 0 with a price"


def test_a_source_that_answers_something_else(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN)
    add(ada, make_collection(ada))
    source.prices = {"PSA 10": {"price": "a lot", "sales": 4, "days": 30}}
    with pytest.raises(SourceUnavailableError):
        collect_medians.collect(get_redis())
    # Too few sales are no value.
    source.prices = {"PSA 10": {"price": 5, "sales": 2, "days": 30}}
    source.refusal = httpx2.Response(429, headers={"Retry-After": "900"})
    assert collect_medians.collect(get_redis()) == "0 cards, 0 with a price"
    source.refusal = None
    assert collect_medians.collect(get_redis()) == "0 cards, 0 with a price"
    assert len(source.asked) == 2
    get_redis().flushdb()
    assert collect_medians.collect(get_redis()) == "1 cards, 0 with a price"


def test_the_list_says_what_is_missing_and_what_pays(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    settings: Settings,
    owner_engine: Engine,
) -> None:
    settings.graded_sales = "assetra"
    names = {str(n): f"OP01-00{n}" for n in range(1, 8)}
    publish(
        *(
            replace(PLAIN, external_id=f"{n}:Normal", number=number, quote=usd("100"))
            for n, number in names.items()
        )
    )
    binder = make_collection(ada)
    cards = [add(ada, binder, NAMI | {"number": number}).json()[0] for number in names.values()]
    [pays, not_pays, few, unclear, coming, empty, _] = cards

    def sell(card: str, *amounts: str) -> None:
        for days, amount in enumerate(amounts, start=1):
            done = ada.post(f"{URL}/{card}/sales", json=sale(amount, days))
            assert done.status_code == 201, done.text

    sell(pays, "300", "310", "310", "310", "320")
    sell(not_pays, "120", "120", "120")
    sell(few, "500", "400")
    link = """
        INSERT INTO sale_links (workspace_id, variant_id, provider, status, entry, checked_at)
        SELECT workspace_id, variant_id, 'assetra', :status, CAST(:entry AS jsonb), :checked_at
        FROM owned_cards WHERE id = :card
    """
    with owner_engine.begin() as connection:
        for card, status, entry, checked_at in (
            (unclear, "review", None, utcnow()),
            (coming, "automatic", '{"external_id": "1"}', None),
            (empty, "none", None, utcnow()),
        ):
            values = {"card": card, "status": status, "entry": entry, "checked_at": checked_at}
            connection.execute(text(link), values)
    body = prices(ada)
    assert body["counts"] == {"pays_at_10": 1, "does_not_pay": 1, "unknown": 5}
    shown = {item["card"]["id"]: item for item in body["items"]}
    assert [item["card"]["id"] for item in body["items"]][:2] == [pays, not_pays]
    assert [shown[card]["why"] for card in cards] == [
        None,
        None,
        "few_sales",
        "unclear",
        "on_its_way",
        "no_sales",
        "not_checked",
    ]
    [ten, nine] = shown[few]["prices"]
    assert (ten["value"], ten["low"], ten["high"], ten["sales"]) == (None, "400", "500", 2)
    assert nine["sales"] == 0
    assert shown[pays]["needed"] == shown[few]["needed"] == "145.98"

    assert prices(ada, state="pays")["total"] == 1
    assert prices(ada, state="unknown", limit="2", offset="4")["total"] == 5
    assert [item["card"]["id"] for item in prices(ada, sort="price")["items"]][:2] == [
        pays,
        not_pays,
    ]
    assert prices(ada, q="OP01-003")["items"][0]["card"]["id"] == few

    settings.graded_sales = ""
    assert {item["why"] for item in prices(ada, state="unknown")["items"]} == {"few_sales", "off"}


def test_an_unknown_source_is_refused() -> None:
    with pytest.raises(RuntimeError, match="does not know ebay"):
        check_graded_sources(Settings(graded_sales="assetra,ebay"))


@pytest.mark.parametrize(
    ("amounts", "days_ago", "doubts"),
    [
        ([10_000, 30_000, 49_100], 5, ("few_sales", "wide_range")),
        ([100, 100, 100, 100], 5, ("few_sales",)),
        ([100, 101, 102, 103, 104], 5, ()),
        ([100, 101, 102, 103, 104], 200, ("old_sales",)),
        ([100, 150, 300, 450, 500], 5, ("wide_range",)),
    ],
)
def test_a_value_says_what_speaks_against_it(
    amounts: list[int], days_ago: int, doubts: tuple[str, ...]
) -> None:
    confidence = choose(own(amounts, days_ago), [], None)[TEN].confidence
    assert (confidence.doubts, confidence.is_sure) == (doubts, not doubts)


def test_a_median_of_a_source_is_judged_by_what_it_rests_on() -> None:
    for sales, days, doubts in (
        (5, 90, ()),
        (4, 30, ("few_sales",)),
        (10, 180, ("long_period",)),
    ):
        value = replace(given("60"), sales=sales, days=days)
        assert choose([], [value], None)[TEN].confidence.doubts == doubts


def test_a_doubtful_price_neither_leads_nor_counts_as_paying(
    source: Medians,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    raw = [replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-00{n}") for n in (1, 2, 3)]
    publish(*(replace(card, quote=usd("100")) for card in raw))
    binder = make_collection(ada)
    [doubtful, sure, loses] = [
        add(ada, binder, NAMI | {"number": card.number}).json()[0] for card in raw
    ]
    for card, amounts in (
        (doubtful, ["10000", "30000", "49100"]),
        (sure, ["300"] * 5),
        (loses, ["110"] * 5),
    ):
        for amount in amounts:
            assert ada.post(f"{URL}/{card}/sales", json=sale(amount, 1)).status_code == 201
    for sort, order in (
        ("gain", [sure, doubtful, loses]),
        ("price", [sure, loses, doubtful]),
    ):
        assert [item["card"]["id"] for item in prices(ada, sort=sort)["items"]] == order
    body = prices(ada, state="may_pay")
    assert body["counts"] == {"pays_at_10": 1, "may_pay": 1, "does_not_pay": 1}
    [row] = body["items"]
    assert row["card"]["id"] == doubtful
    assert row["prices"][0]["confidence"] == {
        "level": "low",
        "doubts": ["few_sales", "wide_range"],
    }
    [reason] = [
        item
        for item in ada.get(f"{URL}/{doubtful}/advice").json()["advice"]["reasons"]
        if item["code"] == "top_value_unsure"
    ]
    assert reason["amount"] is None

    # What a person typed is their own judgement.
    scenario = ada.get(f"{URL}/{doubtful}/grading").json()["scenario"]
    scenario["outcomes"][0]["value"] = "500"
    assert ada.put(f"{URL}/{doubtful}/grading", json=scenario).status_code == 200
    assert prices(ada, state="may_pay")["total"] == 0
