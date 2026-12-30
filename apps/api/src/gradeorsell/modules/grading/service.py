"""Grading scenarios of a user's own cards."""

from collections.abc import Callable, Collection, Iterable, Sequence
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
    ONE,
    ZERO,
    Costs,
    Evaluation,
    Outcome,
    Sensitivity,
    evaluate,
    sensitivity,
)
from gradeorsell.modules.grading.fees import PSA, Charge, charge_for, charge_that_pays
from gradeorsell.modules.grading.models import GradingCosts, GradingScenario
from gradeorsell.modules.grading.scenario import (
    Scenario,
    UsualCosts,
    new_scenario,
    starting_costs,
    with_sending,
)
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing import medians, sales
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.graded_values import GradedValue, SoldRaw, choose
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.sale_values import Summary

# Estimates and grading both assume a card in this condition.
RAW = "near_mint"

CENT = Decimal("0.01")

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
    """The possible grades, with the values and extra charges that were used."""
    costs: Costs | None
    """None until the grading fee is known."""
    fee: Charge | None
    """From the price list, for the raw value and in the scenario's currency."""
    top_fee: Charge | None
    """The same for the value of the top grade, or for the one it needs while that is unknown."""
    summaries: Sequence[Summary]
    """Of all recorded sales, in their own currencies and also where they are too few."""
    sales: list[Summary]
    """Recorded sales that are enough for a value, in the scenario's currency."""
    sold_raw: Decimal | None
    """What ungraded copies sold for, when an estimate was used that is clearly above it."""
    graded: dict[Decimal, GradedValue]
    """What each grade of the company sells for, whoever took the median."""
    acquisition_cost: Decimal | None
    result: Evaluation | None
    """None until the grading fee is known."""

    @property
    def sensitivity(self) -> list[Sensitivity]:
        """Calculated only when it is read, because lists of cards do not show it."""
        if self.costs is None or self.raw_value is None:
            return []
        return sensitivity(self.raw_value, self.outcomes, self.costs)

    @property
    def top_upcharge(self) -> Decimal:
        """Also while the value of the top grade, and so its charge in `outcomes`, is unknown."""
        listed = self.top_fee.amount - self.fee.amount if self.fee and self.top_fee else ZERO
        return max(_top(self.outcomes).upcharge, listed)


def usual_costs(session: Session, actor: Actor, currency: Currency) -> UsualCosts:
    """What the user filled in, else the costs of the last scenario, else what can be known."""
    rates = currencies.latest(session)

    def from_dollars(wanted: Currency) -> Callable[[Decimal], Decimal]:
        return lambda amount: (rates.convert(amount, PSA.currency, wanted) or ZERO).quantize(CENT)

    usual = session.get(GradingCosts, actor.workspace_id)
    if usual is not None:
        return UsualCosts.model_validate(
            with_sending(usual.inputs, from_dollars(usual.inputs["currency"]))
        )
    previous = session.scalar(
        select(GradingScenario)
        .where(GradingScenario.workspace_id == actor.workspace_id)
        .order_by(GradingScenario.updated_at.desc())
        .limit(1)
    )
    if previous:
        return UsualCosts.model_validate(previous.inputs)
    return starting_costs(currency, from_dollars(currency))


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
        given=medians.of_products(session, [product]).get(product.id, ()) if product else (),
        sold=medians.of_ungraded(session, [product]).get(product.id) if product else None,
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
    given = medians.of_products(session, (product for _, product in matches.values()))
    sold = medians.of_ungraded(session, (product for _, product in matches.values()))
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
            own or usual,
            product,
            summaries.get(variant_id, ()),
            rates,
            given=given.get(product.id, ()) if product else (),
            sold=sold.get(product.id) if product else None,
            is_saved=own is not None,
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
    given: Iterable[GradedValue] = (),
    sold: SoldRaw | None = None,
    acquisition_cost: Decimal | None = None,
    is_saved: bool = False,
) -> Assessment:
    """Fill in what the user left empty from estimates and sales, and evaluate.

    `given` are medians that a source took from sales that we do not have, and `sold` is
    the same for the ungraded card.
    """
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
    graded = choose(
        (item for item in known if item.bucket.grading_company == scenario.company),
        medians.in_currency(given, scenario.currency, rates)
        if scenario.company == PSA.company
        else (),
        raw_value,
    )
    outcomes = scenario.possible({grade: item.value for grade, item in graded.items()})
    fee, top_fee = _listed_fees(scenario, raw_value, _top(outcomes), rates)
    if fee is not None:
        outcomes = [
            item
            if item.upcharge or not (extra := _extra(item, scenario, fee, rates))
            else replace(item, upcharge=extra)
            for item in outcomes
        ]
    costs = scenario.costs(fee.amount if fee else None)
    return Assessment(
        is_saved=is_saved,
        scenario=scenario,
        estimate=estimate,
        estimated_value=estimated_value,
        rate_day=rates.day if used - {scenario.currency} else None,
        raw_value=raw_value,
        raw_source=source,
        outcomes=outcomes,
        costs=costs,
        fee=fee,
        top_fee=top_fee,
        summaries=summaries,
        sales=known,
        sold_raw=(
            rates.convert(sold.value, sold.currency, scenario.currency)
            if sold
            and source == "estimate"
            and estimate
            and estimate.amount is not None
            and estimate.currency == sold.currency
            and sold.contradicts(estimate.amount)
            else None
        ),
        graded=graded,
        acquisition_cost=acquisition_cost,
        result=evaluate(raw_value, outcomes, costs, acquisition_cost=acquisition_cost)
        if costs is not None
        else None,
    )


def _top(outcomes: Iterable[Outcome]) -> Outcome:
    return max(
        (item for item in outcomes if item.grade is not None), key=lambda item: item.grade or ZERO
    )


def _charge(value: Decimal | None, scenario: Scenario, rates: Rates) -> Charge | None:
    """In the scenario's currency. None when that cannot be converted."""
    dollars = None if value is None else rates.convert(value, scenario.currency, PSA.currency)
    charge = charge_for(dollars, has_bulk=scenario.has_bulk)
    return _in_currency(charge, scenario, rates)


def _in_currency(charge: Charge, scenario: Scenario, rates: Rates) -> Charge | None:
    amount = rates.convert(charge.amount, PSA.currency, scenario.currency)
    return None if amount is None else Charge(charge.level, amount)


def _extra(item: Outcome, scenario: Scenario, fee: Charge, rates: Rates) -> Decimal:
    """What the company adds when the card is worth more at this grade. It gives nothing back."""
    charge = None if item.value is None else _charge(item.value, scenario, rates)
    return max(ZERO, charge.amount - fee.amount) if charge else ZERO


def _listed_fees(
    scenario: Scenario, raw_value: Decimal | None, top: Outcome, rates: Rates
) -> tuple[Charge | None, Charge | None]:
    """For the raw value and for the top grade. None when the user's own amount counts."""
    if scenario.fees != "price_list":
        return None, None
    fee = _charge(raw_value, scenario, rates)
    others = scenario.costs(ZERO)
    # An extra charge that the user filled in counts instead of the one from the list.
    if fee is None or others is None or raw_value is None or top.upcharge:
        return fee, fee
    if scenario.selling_rate >= ONE:
        return fee, fee
    if top.value is not None:
        charge = _charge(top.value, scenario, rates)
    else:

        def needed(dollars: Decimal) -> Decimal:
            """The value at which the top grade pays for this fee, in dollars."""
            amount = rates.convert(dollars, PSA.currency, scenario.currency) or ZERO
            value = raw_value + (others.grading + amount) / (ONE - scenario.selling_rate)
            return rates.convert(value, scenario.currency, PSA.currency) or ZERO

        charge = _in_currency(charge_that_pays(needed, has_bulk=scenario.has_bulk), scenario, rates)
    return fee, charge if charge and charge.amount > fee.amount else fee


def filled(assessment: Assessment) -> Scenario:
    """The scenario with every value that was used written into it, and the fees of that day."""

    def stored(value: Decimal | None) -> Decimal | None:
        return None if value is None else value.quantize(Decimal("0.0001"))

    used = {item.grade: item for item in assessment.outcomes}
    scenario = assessment.scenario
    fee = scenario.grading_fee if assessment.fee is None else stored(assessment.fee.amount)
    return scenario.model_copy(
        update={
            "raw_value": stored(assessment.raw_value),
            "fees": "own",
            "grading_fee": fee,
            "outcomes": [
                item.model_copy(
                    update={
                        "value": stored(used[item.grade].value),
                        "upcharge": stored(used[item.grade].upcharge),
                    }
                )
                for item in scenario.outcomes
            ],
        }
    )
