"""Which prices are sound enough to rank a card by. All cards and prices are invented."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest

from gradeorsell.modules.intelligence.integrity import agrees, price_fault
from gradeorsell.modules.intelligence.signals import Reason, left_out, rank
from test_market_signals import D40, TODAY, listing


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({}, None),
        # AR-01 and AR-09: the source went silent, or no longer lists the card.
        ({"priced_on": TODAY - timedelta(days=3)}, None),
        ({"priced_on": TODAY - timedelta(days=4)}, "stale"),
        ({"priced_on": None}, "stale"),
        # MM-10
        ({"currency": "JPY"}, "currency"),
        ({"currency": ""}, "currency"),
        # MD-04 and MF-10
        ({"moved_on": TODAY - timedelta(weeks=8)}, "standing"),
        ({"moved_on": TODAY - timedelta(weeks=8, days=-1)}, None),
        ({"moved_on": None}, "no_history"),
        # AR-02 and AR-10: a jump that nobody can see is not "no jump".
        ({"month_ago": None}, "no_history"),
        ({"quarter_ago": None}, None),
        # MD-01
        ({"released_on": date(2016, 12, 31)}, "unconfirmed"),
        ({"released_on": date(2017, 1, 1)}, None),
        ({"released_on": date(2016, 12, 31), "second": Decimal(32)}, None),
        ({"released_on": date(2016, 12, 31), "second": Decimal("31.9")}, "contradicted"),
        # MD-03: a second source counts for a new card too.
        ({"second": Decimal("53.3")}, None),
        ({"second": Decimal("53.4")}, "contradicted"),
        ({"low": None}, "no_offer"),
        ({"low": Decimal("44.01")}, "no_offer"),
        ({"low": Decimal(44)}, None),
        ({"price": Decimal("19.99")}, "price"),
        ({"released_on": TODAY - timedelta(days=364)}, "young"),
        ({"set_name": "Jumbo Cards"}, "oversized"),
    ],
)
def test_the_reason_is_named(changes: dict[str, Any], reason: Reason | None) -> None:
    card = listing("Card", **changes)
    assert left_out(card, TODAY) == reason
    assert len(rank([card], TODAY)) == (reason is None)


@pytest.mark.parametrize(
    "changes",
    [
        {"priced_on": TODAY - timedelta(days=4)},
        {"moved_on": TODAY - timedelta(weeks=8)},
        {"currency": "ILS"},
    ],
)
def test_a_price_without_a_market_is_no_witness_either(changes: dict[str, Any]) -> None:
    """MF-10: such cards also spoke for the others of their character and of their kind."""
    others = [listing(f"Someone ({n})", "100", **changes) for n in "abcdef"]
    found = {signal.key: signal for signal in rank([listing("Someone (x)"), *others], TODAY)}
    assert (found["Someone (x)"].others, found["Someone (x)"].peers) == (0, 0)


def test_an_old_card_still_speaks_for_its_character() -> None:
    """Its level is not confirmed, but nothing is wrong with its change."""
    old = [listing(f"Someone ({n})", released_on=date(2005, 1, 1)) for n in "abcde"]
    [found] = rank([listing("Someone (x)"), *old], TODAY)
    assert found.others == 5
    assert all(price_fault(card, TODAY) is None for card in old)


@pytest.mark.parametrize(("second", "agree"), [("32", True), ("31.99", False), ("53.33", True)])
def test_a_second_source_may_be_a_quarter_off(second: str, agree: bool) -> None:
    assert agrees(D40, Decimal(second)) is agree
