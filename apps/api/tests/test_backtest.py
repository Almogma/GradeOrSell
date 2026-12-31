"""The seven faults that the audit found in the first backtest, each on a few invented cards.

The scripts stand outside the application, in scripts/research. The prices they are for are not in
the repository, so what they printed is in docs/research/v2/evidence/backtest.txt.
"""

import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd
import pytest

from gradeorsell.modules.buying.service import STANDARD
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.scenario import SELLING_FIXED, SELLING_RATE
from gradeorsell.modules.intelligence.trading import Route

sys.path.append(str(Path(__file__).parents[3] / "scripts/research"))

import backtest
import download
import panel

FIRST = pd.Timestamp("2025-01-05")
ENGLISH = 3


def days(count: int) -> pd.DatetimeIndex:
    return pd.date_range(FIRST, periods=count, freq="7D")


def cards(count: int, **columns: Any) -> pd.DataFrame:
    """Cards of one day that all cost $100 and are $100 four weeks after they were bought."""
    usual: dict[str, Any] = {
        "key": [f"card {number}" for number in range(count)],
        "day": FIRST,
        "market": ENGLISH,
        "whom": [f"character {number}" for number in range(count)],
        "set": [f"set {number}" for number in range(count)],
        "jumped": False,
        "is_bought": True,
        "now": 100.0,
        "paid": 100.0,
        "raw4": 100.0,
        "last4": 100.0,
        "random": [number / count for number in range(count)],
        **dict.fromkeys(backtest.PICKS[:-1], 50.0),
    }
    return pd.DataFrame(usual | columns)


def test_equal_cards_are_not_chosen_by_their_score() -> None:
    """PM-06 and AI-15: "breadth alone" took the best scored one among equals."""
    some = cards(40, score=list(range(40, 0, -1)))
    assert set(backtest.ten_of(some, "score").key) == {f"card {n}" for n in range(10)}
    # The last ones have the highest random number, and the lowest score.
    assert set(backtest.ten_of(some, "breadth").key) == {f"card {n}" for n in range(30, 40)}


def test_every_way_chooses_from_the_same_cards() -> None:
    """PM-07: only the score left out the cards that jumped."""
    jumped = [number < 20 for number in range(140)]
    some = cards(140, jumped=jumped, **dict.fromkeys(backtest.PICKS[:-1], range(140, 0, -1)))
    chosen = backtest.picked(some)
    assert {pick for _, _, pick in chosen} == set(backtest.PICKS)
    for picked in chosen.values():
        assert not picked.jumped.any()


def test_the_best_way_is_named_by_sales_that_were_over() -> None:
    """PM-08: the halves of the first backtest shared most of their weeks."""
    weeks, lines = 4, []
    for index, day in enumerate(days(30)):
        is_late = index >= 25
        lines += [
            {"day": day, "market": ENGLISH, "pick": "score", "more": 0.1, "net": 0.1},
            # What it brings from the 25th week on is only known when the last week has begun.
            {
                "day": day,
                "market": ENGLISH,
                "pick": "breadth",
                "more": 99.0 if is_late else 0.0,
                "net": 0.0,
            },
        ]
    [line] = backtest.walk_forward(pd.DataFrame(lines), weeks).to_dict("records")
    assert line["chosen"] == "score 100%"
    assert line["net"] == pytest.approx(0.1)


def test_a_card_without_a_price_at_the_end_was_still_bought() -> None:
    """PM-09: such cards were never chosen, so nobody ever lost them."""
    some = pd.concat([cards(2, raw4=[100.0, None]), cards(1, day=FIRST + pd.Timedelta(weeks=9))])
    chosen = {(FIRST, ENGLISH, "score"): some[some.day == FIRST]}
    [line] = backtest.results(some, chosen, 4, backtest.Assumed()).to_dict("records")
    kept = 100 * 0.95 * (1 - 0.1325) - 0.40 - 5
    kept_part = kept / (105 * 1.18) - 1
    assert line["net"] == pytest.approx((kept_part - 1) / 2)
    assert line["bought"] == 1
    # The kind way of the first backtest, for comparison.
    dropped = backtest.results(some, chosen, 4, backtest.Assumed(unsold="dropped"))
    assert dropped.net[0] == pytest.approx(kept_part)


def test_a_card_that_nobody_offers_a_week_later_is_not_bought() -> None:
    some = pd.concat(
        [cards(2, is_bought=[True, False]), cards(1, day=FIRST + pd.Timedelta(weeks=9))]
    )
    chosen = {(FIRST, ENGLISH, "score"): some[some.day == FIRST]}
    [line] = backtest.results(some, chosen, 4, backtest.Assumed()).to_dict("records")
    assert line["bought"] == 0.5


def test_it_counts_the_costs_of_the_application() -> None:
    """SA-10: the script had copies that nothing compared."""
    route = Route.of(STANDARD, Costs(Decimal(0), SELLING_RATE, SELLING_FIXED))
    prices = [3.0, 20.0, 69.99, 70.0, 70.01, 75.0, 250.0, 2000.0]
    rows = cards(len(prices), paid=prices, raw4=[price * 1.4 for price in prices])
    expected = [
        float(
            route.resale(Decimal(str(price * 1.4 * 0.95))) / route.acquisition(Decimal(str(price)))
            - 1
        )
        for price in prices
    ]
    assert list(backtest.net(rows, 4, backtest.Assumed())) == pytest.approx(expected)


def test_weeks_that_overlap_count_once() -> None:
    """PM-11: "tested on 85,514 cards" counted every card again in every week."""
    assert backtest.periods(days(26).to_series(), 13) == 2
    assert backtest.periods(days(27).to_series(), 13) == 3


def test_two_periods_say_nothing() -> None:
    """PM-10: ranges were shown where there was no edge to show."""
    line = pd.DataFrame({"day": days(26), "more": [0.1, 0.2] * 13})
    assert backtest.interval(line, "more", 13) is None
    long = pd.DataFrame({"day": days(80), "more": [0.1, 0.2] * 40})
    found = backtest.interval(long, "more", 4)
    assert found
    low, high, _ = found
    assert low - 1e-9 <= 0.15 <= high + 1e-9


def test_a_week_knows_nothing_of_later_ones() -> None:
    def prices(later: float) -> Any:
        table = pd.DataFrame({"a": [10.0] * 20 + [later] * 5}, index=days(25))
        return SimpleNamespace(
            cards=pd.DataFrame({"cat": [ENGLISH]}, index=["a"]),
            market=table,
            low=table,
            moved=table,
            priced=table,
            first=pd.Series({"a": FIRST}),
        )

    pd.testing.assert_frame_equal(panel.week_of(prices(10), 19), panel.week_of(prices(9999), 19))


def test_the_download_uses_what_the_project_has() -> None:
    """PM-21."""
    assert download.httpx.__name__ == "httpx2"


def test_a_card_is_sold_the_weeks_after_it_was_bought() -> None:
    """It is bought a week after it was chosen, so the sale is a week later too."""
    prices = pd.DataFrame({"a": [float(week) for week in range(1, 61)]}, index=days(60))
    some = SimpleNamespace(
        days=prices.index,
        cards=pd.DataFrame(index=["a"]),
        **dict.fromkeys(("raw", "low", "mid", "market"), prices),
    )
    rows = pd.DataFrame({"day": [FIRST], "key": ["a"], "jumped": [False]})
    found = backtest.with_outcomes(some, rows).iloc[0]
    assert found.now == 1
    for weeks in backtest.HORIZONS:
        for name in ("raw", "last", "low"):
            assert found[f"{name}{weeks}"] == 2 + weeks
