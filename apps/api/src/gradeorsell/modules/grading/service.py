"""Grading scenarios of a user's own cards."""

from dataclasses import dataclass, replace
from decimal import Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.errors import AppError
from gradeorsell.core.money import Currency
from gradeorsell.modules.grading.economics import Evaluation, Sensitivity, evaluate, sensitivity
from gradeorsell.modules.grading.models import GradingScenario
from gradeorsell.modules.grading.scenario import Scenario, blank, with_costs_of
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.sales import Summary

# Estimates and grading both assume a card in this condition.
RAW = "near_mint"


class NotGradableError(AppError):
    status = 409
    code = "not_gradable"
    message = "Only an ungraded card can be graded."


@dataclass(frozen=True)
class Assessment:
    is_saved: bool
    scenario: Scenario
    estimate: PriceProduct | None
    raw_value: Decimal | None
    """The one that was used: the user's, else the estimate, else recorded sales."""
    sales: list[Summary]
    """Recorded sales in the scenario's currency that are enough for a value."""
    acquisition_cost: Decimal | None
    result: Evaluation | None
    """None until the grading fee is known."""
    sensitivity: list[Sensitivity]


def current(session: Session, actor: Actor, card_id: UUID, currency: Currency) -> Assessment:
    """The saved scenario, or a new one with the costs of the last one."""
    card = _ungraded(session, actor, card_id)
    saved = session.get(GradingScenario, card_id)
    if saved is not None:
        return _assess(session, actor, card, Scenario.model_validate(saved.inputs), is_saved=True)
    previous = session.scalar(
        select(GradingScenario)
        .where(GradingScenario.workspace_id == actor.workspace_id)
        .order_by(GradingScenario.updated_at.desc())
        .limit(1)
    )
    scenario = (
        with_costs_of(Scenario.model_validate(previous.inputs)) if previous else blank(currency)
    )
    return _assess(session, actor, card, scenario, is_saved=False)


def preview(session: Session, actor: Actor, card_id: UUID, scenario: Scenario) -> Assessment:
    card = _ungraded(session, actor, card_id)
    return _assess(session, actor, card, scenario, is_saved=False)


def save(session: Session, actor: Actor, card_id: UUID, scenario: Scenario) -> Assessment:
    actor.require_editor()
    card = _ungraded(session, actor, card_id)
    values = {"inputs": scenario.model_dump(mode="json"), "updated_at": utcnow()}
    session.execute(
        insert(GradingScenario)
        .values(owned_card_id=card.id, workspace_id=actor.workspace_id, **values)
        .on_conflict_do_update(index_elements=["owned_card_id"], set_=values)
    )
    return _assess(session, actor, card, scenario, is_saved=True)


def forget(session: Session, actor: Actor, card_id: UUID) -> None:
    actor.require_editor()
    card = _ungraded(session, actor, card_id)
    session.execute(delete(GradingScenario).where(GradingScenario.owned_card_id == card.id))


def _ungraded(session: Session, actor: Actor, card_id: UUID) -> OwnedCard:
    card = inventory.get(session, actor, card_id)
    if card.grading_company is not None or card.variant.definition.kind != "card":
        raise NotGradableError
    return card


def _assess(
    session: Session, actor: Actor, card: OwnedCard, scenario: Scenario, *, is_saved: bool
) -> Assessment:
    _, product = pricing.matches(session, actor, [card.variant_id]).get(
        card.variant_id, (None, None)
    )
    raw_value = scenario.raw_value
    # No exchange rates yet, so an estimate in another currency cannot be used.
    if raw_value is None and product and product.currency == scenario.currency:
        raw_value = product.amount
    known = [
        item
        for item in sales.summaries(session, actor, card.variant_id, utcnow().date())
        if item.value is not None and item.bucket.currency == scenario.currency
    ]
    if raw_value is None:
        raw_value = next((item.value for item in known if item.bucket.condition == RAW), None)
    by_grade = {
        item.bucket.grade: item.value
        for item in known
        if item.bucket.grading_company == scenario.company
    }
    paid = card.acquisition
    acquisition_cost = None
    if paid.price is not None and paid.currency == scenario.currency:
        acquisition_cost = paid.price + (paid.expenses or 0)
    costs = scenario.costs()
    outcomes = [
        replace(item, value=by_grade.get(item.grade))
        if item.value is None and item.grade is not None
        else item
        for item in scenario.possible()
    ]
    result, moved = None, []
    if costs is not None:
        result = evaluate(raw_value, outcomes, costs, acquisition_cost=acquisition_cost)
        if raw_value is not None:
            moved = sensitivity(raw_value, outcomes, costs)
    return Assessment(
        is_saved=is_saved,
        scenario=scenario,
        estimate=product if product and product.amount is not None else None,
        raw_value=raw_value,
        sales=known,
        acquisition_cost=acquisition_cost,
        result=result,
        sensitivity=moved,
    )
