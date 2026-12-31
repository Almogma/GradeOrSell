"""What has to be true of a card before anything about it counts as advice. Pure functions.

    eligible = identity verified AND price verified AND data fresh
               AND confidence sufficient AND risk acceptable

No score can make up for a closed gate, and what cannot be answered is closed. The seven scores
stand beside each other and are never added up: weights for that would be made up.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from gradeorsell.modules.buying.rules import Caution
from gradeorsell.modules.intelligence.grading_range import GradingRange
from gradeorsell.modules.intelligence.grading_range import Verdict as GradingVerdict
from gradeorsell.modules.intelligence.identity import Oddity
from gradeorsell.modules.intelligence.integrity import Fault
from gradeorsell.modules.intelligence.valuation import Confidence, Refusal, Valuation

Gate = Literal["identity", "price", "fresh", "confidence", "risk"]
GATES: tuple[Gate, ...] = ("identity", "price", "fresh", "confidence", "risk")
Level = Literal["high", "medium", "low", "unknown"]
Score = Literal[
    "market_heat",
    "valuation_quality",
    "liquidity",
    "grading_economics",
    "data_confidence",
    "manipulation_risk",
    "historical_evidence",
]
Warning_ = Literal[
    "jumped",
    "fell",
    "one_day",
    "cheap_offer",
    "contradicted",
    "few_sales",
    "tens_flood",
    "mixed_prints",
    "unusual_ranking",
]
"""What a price that somebody pushed looks like, and what a mistake looks like. `few_sales` and
`tens_flood` are told and close nothing."""
_GRADING_LEVEL: Mapping[GradingVerdict, Level] = {
    "pays": "high",
    "depends": "medium",
    "loses": "low",
}
SERIOUS: frozenset[Warning_] = frozenset(
    {"jumped", "fell", "one_day", "contradicted", "mixed_prints", "cheap_offer", "unusual_ranking"}
)
Status = Literal["verified", "insufficient", "experimental", "suspicious", "stale", "rejected"]
Unknown = Literal["ten_unknown"]
"""Of the 10: its price, how fast their number grows, the age of the set, or earlier sales."""
Reason = (
    Fault
    | Oddity
    | Refusal
    | Warning_
    | Caution
    | Literal["low_confidence", "few_sold", "no_number"]
    | Unknown
)

MANY_SOLD, SOME_SOLD = 13, 3
"""Sales of 90 days: one a week, and one a month."""
HIGH_PLACE, MIDDLE = 80, 50
MEDIAN_IS_OLD = timedelta(days=7)
"""A median of 90 days that was read longer ago may rest on sales that no longer count."""


@dataclass(frozen=True)
class Known:
    """All that the gates look at."""

    oddity: Oddity | None
    has_number: bool
    fault: Fault | None
    valuation: Valuation
    sold: int | None
    """Counted sales in 90 days, raw or graded. None: nobody counted."""
    warnings: frozenset[Warning_] = frozenset()
    heat: float | None = None
    grading: GradingRange | None = None
    factors: float | None = None
    second_source: bool = False


@dataclass(frozen=True)
class Verdict:
    closed: Mapping[Gate, Reason]
    """Each gate that does not let the card pass, and why."""

    @property
    def is_eligible(self) -> bool:
        return not self.closed


def judge(card: Known, today: date) -> Verdict:
    closed: dict[Gate, Reason] = {}
    value, refusal = card.valuation.value, card.valuation.refusal
    if card.oddity:
        closed["identity"] = card.oddity
    elif not card.has_number:
        closed["identity"] = "no_number"
    elif "mixed_prints" in card.warnings:
        closed["identity"] = "mixed_prints"
    if value is None:
        closed["price"] = refusal or "no_sales"
    if card.fault in ("stale", "currency", "no_history"):
        closed["fresh"] = card.fault
    elif value is None:
        # Nobody knows when a copy was last sold.
        closed["fresh"] = refusal or "no_sales"
    elif value.basis == "median" and today - value.until > MEDIAN_IS_OLD:
        closed["fresh"] = "too_old"
    if value is None or value.confidence == "low":
        closed["confidence"] = "low_confidence"
    elif card.sold is None or card.sold < SOME_SOLD:
        closed["confidence"] = "few_sold"
    if serious := sorted(card.warnings & SERIOUS):
        closed["risk"] = serious[0]
    return Verdict({gate: closed[gate] for gate in GATES if gate in closed})


def for_grading(verdict: Verdict, caution: Caution | Unknown | None) -> Verdict:
    """Grading also needs a price of a 10 that will hold."""
    if caution is None or "confidence" in verdict.closed:
        return verdict
    closed: dict[Gate, Reason] = {**verdict.closed, "confidence": caution}
    return Verdict({gate: closed[gate] for gate in GATES if gate in closed})


def status_of(verdict: Verdict, *, is_validated: bool) -> Status:
    """One word for the page. The gravest reason counts."""
    if verdict.is_eligible:
        return "verified" if is_validated else "experimental"
    reasons = set(verdict.closed.values())
    if "contradicted" in reasons:
        return "rejected"
    if "identity" in verdict.closed:
        return "rejected"
    if "risk" in verdict.closed:
        return "suspicious"
    if reasons & {"stale", "too_old"}:
        return "stale"
    return "insufficient"


def scores(card: Known) -> dict[Score, Level]:
    """In words, because a number would claim a precision that none of them has."""
    value = card.valuation.value
    return {
        "market_heat": _by_place(card.heat),
        "valuation_quality": value.confidence if value else "unknown",
        "liquidity": _by_sales(card.sold),
        "grading_economics": _of_grading(card.grading),
        "data_confidence": _of_data(card),
        "manipulation_risk": _of_risk(card.warnings),
        "historical_evidence": _by_place(card.factors),
    }


def confidence_of(card: Known) -> Confidence:
    """How far to trust the opportunity, beside how large it looks. The weakest part decides."""
    order: tuple[Confidence, ...] = ("low", "medium", "high")
    value = card.valuation.value
    levels: Collection[Level] = (
        value.confidence if value else "low",
        _of_data(card),
        "low" if _by_sales(card.sold) == "unknown" else _by_sales(card.sold),
    )
    return next(level for level in order if level in levels)


def _by_place(place: float | None) -> Level:
    if place is None:
        return "unknown"
    return "high" if place >= HIGH_PLACE else "medium" if place >= MIDDLE else "low"


def _by_sales(sold: int | None) -> Level:
    if sold is None:
        return "unknown"
    return "high" if sold >= MANY_SOLD else "medium" if sold >= SOME_SOLD else "low"


def _of_grading(found: GradingRange | None) -> Level:
    if found is None:
        return "unknown"
    return _GRADING_LEVEL[found.verdict]


def _of_data(card: Known) -> Level:
    if card.fault:
        return "low"
    return "high" if card.second_source else "medium"


def _of_risk(warnings: frozenset[Warning_]) -> Level:
    if warnings & SERIOUS:
        return "high"
    return "medium" if warnings else "low"
