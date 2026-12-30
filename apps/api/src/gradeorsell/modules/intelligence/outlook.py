"""What became of cards that stood as high in their market.

Past results, and no forecast of one card. The table comes from `scripts/research/backtest.py`:
151 weeks from 2024-02-13 to 2026-12-29, split at 2025-07-01. The lower number of both halves
counts, for the middle and for both ends. In most of these weeks prices rose, so a market that falls
is worse than all of this. See docs/research/BACKTESTING_RESULTS.md.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Horizon = Literal[13, 26, 52]
"""Weeks."""
HORIZONS: tuple[Horizon, ...] = (13, 26, 52)
DEAREST = Decimal(250)
"""Above it, the past results were about half as good and rest on few cards, so none are given."""
BANDS = 90, 80, 50, 0
"""The lowest score of each band."""


@dataclass(frozen=True)
class Range:
    """Parts of the price that was paid. 0.1 is 10% more."""

    low: Decimal
    """A tenth of the cards did worse."""
    middle: Decimal
    high: Decimal
    """A tenth did better."""


def _range(low: str, middle: str, high: str) -> Range:
    return Range(Decimal(low), Decimal(middle), Decimal(high))


type Market = tuple[str, str]
"""The game and the language."""

_PAST: Mapping[Market, Mapping[Horizon, tuple[Range, ...]]] = {
    ("pokemon", "en"): {
        13: (
            _range("-0.07", "0.10", "0.54"),
            _range("-0.07", "0.08", "0.44"),
            _range("-0.09", "0.05", "0.36"),
            _range("-0.13", "0.02", "0.26"),
        ),
        26: (
            _range("-0.05", "0.28", "1.04"),
            _range("-0.05", "0.23", "0.94"),
            _range("-0.08", "0.17", "0.76"),
            _range("-0.16", "0.10", "0.60"),
        ),
        52: (
            _range("0.07", "0.72", "2.06"),
            _range("0.04", "0.65", "1.97"),
            _range("-0.02", "0.53", "1.67"),
            _range("-0.10", "0.36", "1.42"),
        ),
    },
    ("one-piece", "en"): {
        13: (
            _range("-0.47", "-0.02", "0.47"),
            _range("-0.45", "-0.06", "0.28"),
            _range("-0.44", "-0.11", "0.27"),
            _range("-0.51", "-0.20", "0.15"),
        ),
        26: (
            _range("-0.38", "0.04", "1.11"),
            _range("-0.40", "0.00", "0.83"),
            _range("-0.50", "-0.11", "0.71"),
            _range("-0.65", "-0.27", "0.45"),
        ),
        52: (
            _range("-0.37", "0.59", "4.84"),
            _range("-0.46", "0.45", "3.63"),
            _range("-0.54", "0.16", "3.34"),
            _range("-0.71", "-0.19", "1.34"),
        ),
    },
    ("pokemon", "ja"): {
        13: (
            _range("-0.10", "0.00", "0.21"),
            _range("-0.13", "0.00", "0.14"),
            _range("-0.12", "0.00", "0.16"),
            _range("-0.17", "0.00", "0.11"),
        ),
        26: (
            _range("-0.17", "0.04", "0.53"),
            _range("-0.18", "0.05", "0.45"),
            _range("-0.21", "0.01", "0.44"),
            _range("-0.26", "-0.02", "0.35"),
        ),
        52: (
            _range("-0.06", "0.31", "1.14"),
            _range("-0.14", "0.32", "1.06"),
            _range("-0.23", "0.17", "1.05"),
            _range("-0.31", "0.07", "1.08"),
        ),
    },
}
MARKETS: tuple[Market, ...] = tuple(_PAST)


def past_range(market: Market, horizon: Horizon, score: float) -> Range:
    """Of the band that the score is in."""
    ranges = _PAST[market][horizon]
    return next(found for band, found in zip(BANDS, ranges, strict=True) if score >= band)
