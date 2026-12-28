"""Grading scenarios of a user's own cards."""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError
from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import NO_RATES, Rates
from gradeorsell.modules.grading.economics import (
    Evaluation,
    Outcome,
    Sensitivity,
    evaluate,
    sensitivity,
)
from gradeorsell.modules.grading.models import GradingCosts, GradingScenario
from gradeorsell.modules.grading.scenario import Scenario, UsualCosts, new_scenario
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.sale_values import Summary

# Estimates and grading both assume a card in this condition.
RAW = "near_mint"

RawSource = Literal["user", "estimate", "sales"]


class NotGradableError(AppError):
    status = 409
    code = "not_gradable"
    message = "Only an ungraded card can be graded."


@dataclass(frozen=True)
class Assessment:
    is_saved: bool
    scenario: Scenario
    estimate: PriceProduct | None
    estimated_value: Decimal | None
    """The estimate in the scenario's currency."""
    rate_day: date | None
    """Of the exchange rates, when a value was converted with them."""
    raw_value: Decimal | None
    """The one that was used: the user's, else the estimate, else recorded sales."""
    raw_source: RawSource | None
    outcomes: list[Outcome]
    """The possible grades, with the values that were used."""
    sales: list[Summary]
    """Recorded sales that are enough for a value, in the scenario's currency."""
    acquisition_cost: Decimal | None
    result: Evaluation | None
    """None until the grading fee is known."""

    @property
    def sensitivity(self) -> list[Sensitivity]:
        """Calculated only when it is read, because lists of cards do not show it."""
        costs = self.scenario.costs()
        if costs is None or self.raw_value is None:
            return []
        return sensitivity(self.raw_value, self.outcomes, costs)


def usual_costs(session: Session, actor: Actor, currency: Currency) -> UsualCosts:
    """What the user filled in, else the costs of the last scenario, else nothing yet."""
    usual = session.get(GradingCosts, actor.workspace_id)
    if usual is not None:
        return UsualCosts.model_validate(usual.inputs)
    previous = session.scalar(
        select(GradingScenario)
        .where(GradingScenario.workspace_id == actor.workspace_id)
        .order_by(GradingScenario.updated_at.desc())
        .limit(1)
    )
    return UsualCosts.model_validate(previous.inputs) if previous else UsualCosts(currency=currency)


def save_usual_costs(session: Session, actor: Actor, costs: UsualCosts) -> None:
    actor.require_editor()
    values = {"inputs": costs.model_dump(mode="json"), "updated_at": utcnow()}
    session.execute(
        insert(GradingCosts)
        .values(workspace_id=actor.workspace_id, **values)
        .on_conflict_do_update(index_elements=["workspace_id"], set_=values)
    )


def saved_scenarios(
    session: Session, actor: Actor, card_ids: Collection[UUID]
) -> dict[UUID, Scenario]:
    return {
        row.owned_card_id: Scenario.model_validate(row.inputs)
        for row in session.scalars(
            select(GradingScenario).where(
                GradingScenario.workspace_id == actor.workspace_id,
                one_of(GradingScenario.owned_card_id, card_ids),
            )
        )
    }


def current(session: Session, actor: Actor, card_id: UUID, currency: Currency) -> Assessment:
    """The saved scenario, or a new one with the usual costs."""
    card = _ungraded(session, actor, card_id)
    saved = session.get(GradingScenario, card_id)
    if saved is not None:
        return _assess(session, actor, card, Scenario.model_validate(saved.inputs), is_saved=True)
    scenario = new_scenario(usual_costs(session, actor, currency))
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
    summaries = sales.summaries(session, actor, card.variant_id, utcnow().date())
    paid = card.acquisition
    acquisition_cost = None
    if paid.price is not None and paid.currency is not None:
        # What it cost then, at the rate of then.
        then = {paid.acquired_on} if paid.acquired_on else set()
        rates = currencies.on_days(session, then).get(paid.acquired_on or date.min, NO_RATES)
        acquisition_cost = rates.convert(
            paid.price + (paid.expenses or 0), paid.currency, scenario.currency
        )
    return assess(
        scenario,
        product,
        summaries,
        currencies.latest(session),
        acquisition_cost=acquisition_cost,
        is_saved=is_saved,
    )


def assess_many(
    session: Session, actor: Actor, cards: Sequence[tuple[UUID, UUID]], currency: Currency
) -> dict[UUID, Assessment]:
    """Many ungraded cards at once, given as card and printing.

    Copies of a printing without a scenario of their own share one assessment.
    """
    scenarios = saved_scenarios(session, actor, {card_id for card_id, _ in cards})
    usual = new_scenario(usual_costs(session, actor, currency))
    matches = pricing.matches(session, actor, list({variant_id for _, variant_id in cards}))
    summaries = sales.all_summaries(session, actor, utcnow().date())
    rates = currencies.latest(session)
    shared: dict[UUID, Assessment] = {}
    found = {}
    for card_id, variant_id in cards:
        own = scenarios.get(card_id)
        if own is None and variant_id in shared:
            found[card_id] = shared[variant_id]
            continue
        _, product = matches.get(variant_id, (None, None))
        found[card_id] = assess(
            own or usual, product, summaries.get(variant_id, ()), rates, is_saved=own is not None
        )
        if own is None:
            shared[variant_id] = found[card_id]
    return found


def assess(
    scenario: Scenario,
    product: PriceProduct | None,
    summaries: Iterable[Summary],
    rates: Rates,
    *,
    acquisition_cost: Decimal | None = None,
    is_saved: bool = False,
) -> Assessment:
    """Fill in what the user left empty from estimates and recorded sales, and evaluate."""
    estimate = product if product and product.amount is not None else None
    raw_value = scenario.raw_value
    source: RawSource | None = None if raw_value is None else "user"
    estimated_value = None
    if estimate and estimate.amount is not None and estimate.currency is not None:
        estimated_value = rates.convert(estimate.amount, estimate.currency, scenario.currency)
    if raw_value is None and estimated_value is not None:
        raw_value, source = estimated_value, "estimate"
    summaries = list(summaries)
    known = sales.in_currency(summaries, scenario.currency, rates)
    used = {item.bucket.currency for item in summaries}
    if estimate and estimate.currency:
        used.add(estimate.currency)
    if raw_value is None:
        raw_value = next((item.value for item in known if item.bucket.condition == RAW), None)
        source = None if raw_value is None else "sales"
    by_grade = {
        item.bucket.grade: item.value
        for item in known
        if item.bucket.grading_company == scenario.company
    }
    costs = scenario.costs()
    outcomes = [
        replace(item, value=by_grade.get(item.grade))
        if item.value is None and item.grade is not None
        else item
        for item in scenario.possible()
    ]
    return Assessment(
        is_saved=is_saved,
        scenario=scenario,
        estimate=estimate,
        estimated_value=estimated_value,
        rate_day=rates.day if used - {scenario.currency} else None,
        raw_value=raw_value,
        raw_source=source,
        outcomes=outcomes,
        sales=known,
        acquisition_cost=acquisition_cost,
        result=evaluate(raw_value, outcomes, costs, acquisition_cost=acquisition_cost)
        if costs is not None
        else None,
    )


def filled(assessment: Assessment) -> Scenario:
    """The scenario with every value that was used written into it."""

    def stored(value: Decimal | None) -> Decimal | None:
        return None if value is None else value.quantize(Decimal("0.0001"))

    values = {item.grade: stored(item.value) for item in assessment.outcomes}
    scenario = assessment.scenario
    return scenario.model_copy(
        update={
            "raw_value": stored(assessment.raw_value),
            "outcomes": [
                item.model_copy(update={"value": values[item.grade]}) for item in scenario.outcomes
            ],
        }
    )
