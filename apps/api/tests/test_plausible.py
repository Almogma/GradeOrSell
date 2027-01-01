"""Answers of a source that cannot be right. All prices are invented."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import cast

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.catalog.models import CardSet
from gradeorsell.modules.graded_sales import set_lists
from gradeorsell.modules.graded_sales.source import Listed
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.marketplaces.plausible import (
    ENOUGH,
    Comparison,
    ImplausibleAnswerError,
    Price,
    has_lost_most,
)
from gradeorsell.modules.marketplaces.provider import ListedProduct
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.graded_values import GradedValue, Medians
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.pricing.sync import sync
from test_cards import add, make_collection
from test_pricing import PLAIN, InventedSource, Sync, ada, publish, usd  # noqa: F401

DOLLAR: Price = (Decimal(1), "USD")
NONE: Price = (None, None)


def compare(*after: Price) -> str | None:
    compared = Comparison()
    compared.add(
        {str(n): DOLLAR for n in range(len(after))},
        ((str(n), price) for n, price in enumerate(after)),
    )
    return compared.fault


@pytest.mark.parametrize(
    "after",
    [
        [DOLLAR] * 30,
        # Half of them.
        [DOLLAR] * 15 + [NONE] * 15,
        [(Decimal(5), "USD")] * 15 + [DOLLAR] * 15,
        # Too few to say anything.
        [NONE] * (ENOUGH - 1),
        # Some in another currency is a mistake of the source, and the ranking leaves them out.
        [(Decimal(150), "JPY")] * 15 + [DOLLAR] * 15,
        # R2-01: on the day of its release a set falls by half and more.
        [(Decimal("0.4"), "USD")] * 30,
        [(Decimal("2.9"), "USD")] * 30,
    ],
)
def test_what_can_be_right(after: list[Price]) -> None:
    assert compare(*after) is None


@pytest.mark.parametrize(
    "after",
    [
        [NONE] * ENOUGH,
        [DOLLAR] * 14 + [NONE] * 16,
        # Cents where dollars were, and the other way around.
        [(Decimal(100), "USD")] * 30,
        [(Decimal("0.01"), "USD")] * 30,
        # AR-16: four times the prices, or a quarter of them.
        [(Decimal(4), "USD")] * 30,
        [(Decimal("0.25"), "USD")] * 30,
        [(Decimal(3), "USD")] * 30,
        # A shekel for a dollar, without its label.
        [(Decimal("3.7"), "USD")] * 30,
        # MM-10: a new label switched the comparison off.
        [(Decimal(150), "JPY")] * 30,
        [DOLLAR] * 9 + [(Decimal(1), "ILS")] * 21,
    ],
)
def test_what_cannot_be_right(after: list[Price]) -> None:
    assert compare(*after)


def test_most_of_enough() -> None:
    assert has_lost_most(ENOUGH, 9)
    assert not has_lost_most(ENOUGH, 10)
    assert not has_lost_most(ENOUGH - 1, 0)


MANY = [replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-{n:03}") for n in range(60)]


class InBatches(InventedSource):
    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        for start in range(0, len(self._products), 7):
            yield self._products[start : start + 7]


def stored() -> tuple[int, Decimal | None, int]:
    with session_scope() as session:
        priced, total = session.execute(
            select(func.count(PriceProduct.amount), func.sum(PriceProduct.amount))
        ).one()
        return priced, total, session.scalars(select(func.count()).select_from(PriceSnapshot)).one()


def test_a_broken_answer_replaces_nothing(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    before = stored()
    assert before == (60, Decimal(150), 60)
    for broken in (
        [replace(item, quote=None) for item in MANY],
        [replace(item, quote=usd("250")) for item in MANY],
        [],
    ):
        with pytest.raises(ImplausibleAnswerError):
            sync(InBatches(*broken), "all")
        assert stored() == before


def test_an_answer_that_breaks_off_is_no_success(publish: Sync) -> None:  # noqa: F811
    """AR-04: 24 of 960 products came, and the job said that it succeeded."""
    publish(*MANY)
    some = [replace(item, quote=usd("3")) for item in MANY[:24]]
    with pytest.raises(ImplausibleAnswerError, match="24 of 60 came"):
        sync(InBatches(*some), "all")
    # Those that came are right, so they stay.
    assert stored()[:2] == (60, Decimal(162))


def test_one_set_that_cannot_be_right_does_not_stop_the_others(publish: Sync) -> None:  # noqa: F811
    """R2-01: a new set stopped all prices of its game until a person helped."""
    publish(*MANY)
    # The source names the newest set first.
    odd = [replace(item, quote=usd("0.5")) for item in MANY[:21]]
    rest = [replace(item, quote=usd("3")) for item in MANY[21:]]
    said = sync(InBatches(*odd, *rest), "all")
    assert said.startswith("39 products, 39 price changes, 1 sets held back: 21 of 21 prices")
    assert stored()[:2] == (60, Decimal("169.5"))
    # It is still so days later, while everything else goes on. Then it is the new price.
    days_pass(2)
    assert "1 sets held back" in sync(InBatches(*odd, *rest), "all")
    days_pass(1)
    assert sync(InBatches(*odd, *rest), "all") == "60 products, 21 price changes"
    assert stored()[:2] == (60, Decimal("127.5"))


def days_pass(days: int) -> None:
    """For the prices that are held back."""
    [key] = get_redis().scan_iter("pricing:held:*")
    held = cast(dict[str, str], get_redis().hgetall(key))
    for name, entry in held.items():
        day, said = entry.split(" ")
        first = datetime.fromisoformat(day) - timedelta(days=days)
        get_redis().hset(key, name, f"{first.isoformat()} {said}")


def test_an_outage_is_no_proof_of_a_strange_price(publish: Sync) -> None:  # noqa: F811
    """R2-06: every set was last seen days ago, so the first wrong answer was taken."""
    publish(*MANY)
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=utcnow() - timedelta(days=4)))
    odd = [replace(item, quote=usd("250")) for item in MANY[:21]]
    assert "1 sets held back" in sync(InBatches(*odd, *MANY[21:]), "all")
    assert stored()[:2] == (60, Decimal(150))


def test_a_mistake_waits_from_its_own_first_day(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    odd, odder = ([replace(item, quote=usd(p)) for item in MANY[:21]] for p in ("250", "2500"))
    sync(InBatches(*odd, *MANY[21:]), "all")
    days_pass(4)
    # Another strange price is another mistake.
    assert "held back" in sync(InBatches(*odder, *MANY[21:]), "all")
    days_pass(4)
    # The source was right in between, so the days before do not count.
    assert "held back" not in sync(InBatches(*MANY), "all")
    assert "held back" in sync(InBatches(*odder, *MANY[21:]), "all")
    assert stored()[:2] == (60, Decimal(150))


def test_prices_that_are_gone_for_good_are_gone_after_days(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    without = [*(replace(item, quote=None) for item in MANY[:21]), *MANY[21:]]
    assert "held back" in sync(InBatches(*without), "all")
    days_pass(3)
    sync(InBatches(*without), "all")
    assert stored()[0] == 39


def test_many_wrong_prices_do_not_stop_a_source_that_is_mostly_right(
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish(*MANY)
    monkeypatch.setattr("gradeorsell.modules.pricing.sync.GIVE_UP", 20)
    odd = [replace(item, quote=usd("250")) for item in MANY[21:42]]
    assert sync(InBatches(*MANY[:21], *odd, *MANY[42:]), "all").startswith("39 products")


def test_a_source_that_is_broken_as_a_whole_does_not_heal_by_waiting(
    publish: Sync,  # noqa: F811
) -> None:
    publish(*MANY)
    before = stored()
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=utcnow() - timedelta(days=9)))
    with pytest.raises(ImplausibleAnswerError):
        sync(InBatches(*(replace(item, quote=usd("250")) for item in MANY)), "all")
    assert stored() == before


def test_a_broken_source_is_not_read_to_the_end(
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish(*MANY)
    monkeypatch.setattr("gradeorsell.modules.pricing.sync.GIVE_UP", 20)
    read: list[int] = []

    class Counting(InBatches):
        def products(self, part: str) -> Iterator[list[ListedProduct]]:
            for batch in super().products(part):
                read.append(len(batch))
                yield batch

    with pytest.raises(ImplausibleAnswerError):
        sync(Counting(*(replace(item, quote=usd("250")) for item in MANY)), "all")
    assert sum(read) == 21


def test_the_set_that_ends_the_patience_is_not_saved(
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It was held back, and then saved like the few prices that are left at the end."""
    cards = [replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-{n:03}") for n in range(75)]
    publish(*cards)
    monkeypatch.setattr("gradeorsell.modules.pricing.sync.GIVE_UP", 45)
    odd = [replace(item, quote=usd("250")) for item in cards]

    class InSets(InventedSource):
        def products(self, part: str) -> Iterator[list[ListedProduct]]:
            yield from (cards[:30], odd[30:51], odd[51:])

    with pytest.raises(ImplausibleAnswerError):
        sync(InSets(*cards), "all")
    assert stored()[:2] == (75, Decimal("187.5"))


def test_products_that_left_long_ago_are_not_missed(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=utcnow() - timedelta(days=31)))
    assert sync(InBatches(*MANY[:24]), "all") == "24 products, 0 price changes"


def test_an_ordinary_answer_arrives_whole(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    new = [replace(PLAIN, external_id="new:Normal", number="OP01-100")]
    risen = [replace(item, quote=usd("3")) for item in MANY]
    assert sync(InBatches(*risen, *new), "all") == "61 products, 61 price changes"
    assert stored()[:2] == (61, Decimal("182.5"))


def test_a_person_can_say_that_it_is_right(publish: Sync) -> None:  # noqa: F811
    publish(*MANY)
    sync(InBatches(*(replace(item, quote=usd("250")) for item in MANY)), "all", is_trusted=True)
    assert stored()[1] == Decimal(15000)


def entry(number: int) -> Listed:
    return Listed(str(number), "Card", "Set", f"{number:03}", "", "en", 1, "")


def test_a_list_of_a_set_does_not_shrink_to_nothing(register: Register) -> None:
    browser: TestClient = register("ada@example.com")
    add(browser, make_collection(browser))
    whole = set_lists.Found("key", tuple(entry(n) for n in range(40)))
    first = utcnow()
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
        bind_workspace(session, workspace_id)
        card_set = session.scalars(select(CardSet)).first()
        assert card_set
        own = set_lists.OwnSet("en", card_set.name, card_set.game_slug, card_set.id)
        set_lists.store(session, "assetra", own, whole, first)
        later = first + timedelta(days=30)
        set_lists.store(session, "assetra", own, set_lists.Found("key"), later)
        known = set_lists.of(session, "assetra", own)
        assert known
        assert len(known.entries) == 40
        # It is asked again when it is due, and not each hour.
        assert set_lists.read_times(session, "assetra")[own.id, "en"] == later
        set_lists.store(session, "assetra", own, set_lists.Found("other", (entry(1),)), later)
        session.expire_all()
        known = set_lists.of(session, "assetra", own)
        assert known
        assert len(known.entries) == 1
        session.rollback()


def test_medians_that_have_a_grade_are_counted() -> None:
    ten = Medians((GradedValue(Decimal(10), Decimal(5), "USD", sales=5, days=9),))
    with session_scope() as session:
        medians.store(session, "oneprice", {"1": ten, "2": Medians()}, "USD", utcnow())
        assert medians.count_priced(session, "oneprice", ["1", "2", "3"]) == 1
        session.rollback()
