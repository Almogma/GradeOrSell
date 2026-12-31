"""Every calculation that says something about a card, with its version and how far it is proven.

The page shows a result as validated only when its engine is validated here, and only the
independent reviewer changes a state to that. A change of a rule raises its version, so results of
two versions never mix. See docs/research/v2/11_MODEL_GOVERNANCE.md.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from gradeorsell.modules.intelligence.signals import METHOD

Engine = Literal["valuation", "heat", "undervalued", "grading", "factors"]
Kind = Literal["observation", "relationship", "hypothesis", "model"]
"""What was seen, what went together in the past, what is only supposed, or what was tested on data
that it had not seen."""
State = Literal["validated", "experimental", "rejected"]


@dataclass(frozen=True)
class Model:
    version: int
    kind: Kind
    state: State
    document: str
    """In docs/research/v2."""


MODELS: Mapping[Engine, Model] = {
    "valuation": Model(1, "model", "experimental", "05_MARKET_VALUATION_MODEL.md"),
    "heat": Model(1, "observation", "experimental", "06_MARKET_HEAT_INTELLIGENCE.md"),
    "undervalued": Model(1, "hypothesis", "experimental", "07_UNDERVALUED_CARD_ENGINE.md"),
    "grading": Model(2, "hypothesis", "experimental", "08_GRADING_ECONOMICS_V2.md"),
    "factors": Model(METHOD, "relationship", "experimental", "10_BACKTESTING_METHODOLOGY.md"),
}


def is_validated(engine: Engine) -> bool:
    """With the values that it rests on."""
    return all(MODELS[name].state == "validated" for name in ("valuation", engine))


def versions() -> dict[str, int]:
    """Kept with every result."""
    return {name: model.version for name, model in MODELS.items()}
