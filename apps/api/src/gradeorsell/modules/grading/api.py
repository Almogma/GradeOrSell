from datetime import date, datetime
from typing import cast
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Amount, Calculated, Currency, Ratio, Result
from gradeorsell.modules.grading import service
from gradeorsell.modules.grading.economics import BreakEven, Factor, Status
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.grading.scenario import Scenario, UsualCosts
from gradeorsell.modules.inventory.values import Grade, GradingCompany
from gradeorsell.modules.pricing.sales_api import ConfidenceOut, SaleSummary

router = APIRouter(prefix="/cards/{card_id}/grading", tags=["grading"])


costs_router = APIRouter(prefix="/grading-costs", tags=["grading"])


class _FromResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class NetResult(_FromResult):
    proceeds: Result | None
    versus_raw: Result | None
    total_profit: Result | None
    """Against what the card cost. Not part of the decision, because that is spent."""


class ExpectedResult(_FromResult):
    """Averages over the user's own odds. Not a prediction."""

    proceeds: Result
    versus_raw: Result
    return_on_grading: Ratio | None
    chance_of_loss: Ratio
    expected_shortfall: Result
    risk_adjusted: Result
    worst: Result
    best: Result
    break_even_grading_cost: Result
    break_even: BreakEven
    break_even_probability: Ratio | None
    versus_raw_without_top_grade: Result | None
    versus_raw_with_top_grade: Result


class EvaluationResult(_FromResult):
    status: Status
    missing: list[Grade | None]
    is_raw_value_missing: bool
    odds_total: Ratio
    raw: NetResult
    outcomes: list[NetResult]
    """In the order of the scenario's outcomes."""
    expectation: ExpectedResult | None


class SensitivityResult(_FromResult):
    """The expected gain over selling raw when one input is 20% lower or higher."""

    factor: Factor
    lower: Result
    higher: Result


class RawEstimate(BaseModel):
    amount: Calculated
    """In the scenario's currency."""
    seen_at: datetime


class ChargeOut(_FromResult):
    """The level of the price list that is used, in the scenario's currency."""

    level: str
    amount: Calculated


class LevelOut(_FromResult):
    name: str
    fee: Amount
    limit: Amount | None
    """The highest value of a card. Null: any value."""
    days: tuple[int, int]
    """Business days, as the company estimates them."""
    is_for_members: bool
    min_cards: int | None
    most_per_month: int | None


class GrowthOut(_FromResult):
    """What the last level adds for each `step`, or part of it, of a value over `above`."""

    above: Amount
    step: Amount
    fee: Amount


class PriceListOut(_FromResult):
    company: GradingCompany
    currency: Currency
    url: str
    read_on: date
    levels: list[LevelOut]
    growth: GrowthOut


class GradedValueOut(BaseModel):
    """The median of completed sales at one grade."""

    model_config = ConfigDict(from_attributes=True)

    grade: Grade
    value: Calculated
    sales: int
    days: int
    """How far back they go."""
    source: str
    """Who took the median. Empty: it is of the sales in this application."""
    confidence: ConfidenceOut


class GradingAssessment(BaseModel):
    is_saved: bool
    scenario: Scenario
    estimate: RawEstimate | None
    """Null also when its currency cannot be converted."""
    rate_day: date | None
    """The day of the exchange rates, when values were converted with them."""
    raw_value: Calculated | None
    sales: list[SaleSummary]
    """Recorded sales that stand in for values that are not filled in."""
    graded: list[GradedValueOut]
    """What each grade sells for, which stands in for values that are not filled in."""
    acquisition_cost: Calculated | None
    fee: ChargeOut | None
    """For the raw value. Null when the user's own amount counts."""
    upcharges: list[Calculated]
    """What was added for each of the scenario's outcomes, in their order."""
    result: EvaluationResult | None
    """Null until the grading fee is filled in."""
    sensitivity: list[SensitivityResult]

    @classmethod
    def of(cls, found: service.Assessment) -> "GradingAssessment":
        estimate = found.estimate
        return cls(
            is_saved=found.is_saved,
            scenario=found.scenario,
            estimate=RawEstimate(amount=found.estimated_value, seen_at=estimate.seen_at)
            if estimate and found.estimated_value is not None
            else None,
            rate_day=found.rate_day,
            raw_value=found.raw_value,
            sales=[SaleSummary.of(item) for item in found.sales],
            graded=[GradedValueOut.model_validate(item) for item in found.graded.values()],
            acquisition_cost=found.acquisition_cost,
            fee=ChargeOut.model_validate(found.fee) if found.fee else None,
            upcharges=[item.upcharge for item in found.outcomes],
            result=EvaluationResult.model_validate(found.result) if found.result else None,
            sensitivity=[SensitivityResult.model_validate(item) for item in found.sensitivity],
        )


@router.get("")
def get_grading(card_id: UUID, actor: CurrentActor, db: Db) -> GradingAssessment:
    """The saved scenario of an ungraded card, or a new one to fill in."""
    currency = cast(Currency, actor.user.preferences.currency)
    return GradingAssessment.of(service.current(db, actor, card_id, currency))


@router.post("/preview")
def preview_grading(
    card_id: UUID, body: Scenario, actor: CurrentActor, db: Db
) -> GradingAssessment:
    """Calculate without saving."""
    return GradingAssessment.of(service.preview(db, actor, card_id, body))


@router.put("")
def save_grading(card_id: UUID, body: Scenario, actor: CurrentActor, db: Db) -> GradingAssessment:
    return GradingAssessment.of(service.save(db, actor, card_id, body))


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def forget_grading(card_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.forget(db, actor, card_id)


@costs_router.get("")
def get_usual_costs(actor: CurrentActor, db: Db) -> UsualCosts:
    """What the user usually pays, for cards without a scenario of their own."""
    return service.usual_costs(db, actor, cast(Currency, actor.user.preferences.currency))


@costs_router.get("/price-list")
def get_price_list(actor: CurrentActor) -> PriceListOut:
    """What the grading company charges, as it was read on its page on that day."""
    return PriceListOut.model_validate(PSA)


@costs_router.put("")
def save_usual_costs(body: UsualCosts, actor: CurrentActor, db: Db) -> UsualCosts:
    service.save_usual_costs(db, actor, body)
    return body
