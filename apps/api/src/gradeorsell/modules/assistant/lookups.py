"""What the assistant can look up. Each lookup reads what a page of the app shows.

Notes, certification numbers and purchase sources are left out, because no question here
needs them and the results leave this server.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy.orm import Session

from gradeorsell.core.config import get_settings
from gradeorsell.core.errors import AppError
from gradeorsell.core.money import Amount, Currency, Result, plain
from gradeorsell.modules.assistant.model import Tool
from gradeorsell.modules.card_list.api import CardQuery, list_cards
from gradeorsell.modules.grading.api import get_grading
from gradeorsell.modules.grading.service import NotGradableError
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, get_card
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.notifications.api import AlertQuery, list_alerts
from gradeorsell.modules.pricing.api import (
    get_movers,
    get_portfolio,
    get_price,
    get_value_over_time,
)
from gradeorsell.modules.pricing.sales_api import list_sales
from gradeorsell.modules.recommendations import service as recommendations
from gradeorsell.modules.recommendations.api import (
    CardAdvice,
    OpportunityOut,
    OpportunityQuery,
    get_advice,
    get_past_advice,
    list_opportunities,
    with_cards,
)
from gradeorsell.modules.recommendations.rules import Category
from gradeorsell.modules.submissions import service as submissions
from gradeorsell.modules.submissions.api import get_submission, list_submissions, own_results

MAX_RESULT = 60_000
LookupName = Literal[
    "collection_overview",
    "collection_value_over_time",
    "price_changes",
    "find_cards",
    "grading_advice",
    "card_details",
    "plan_grading_budget",
    "submissions",
    "submission_details",
    "submission_if_graded",
    "alerts",
]
Limit = Annotated[int, Field(ge=1, le=30)]


class LookupFailedError(Exception):
    """Told to the model, which can then ask in another way."""


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Nothing(_Input):
    pass


class Period(_Input):
    days: Literal[7, 30, 90, 365] = 30


class FindCards(_Input):
    text: Annotated[str, Field(max_length=100, description="Name, number or set")] = ""
    game: Annotated[str | None, Field(description="such as one-piece, pokemon or naruto")] = None
    state: inventory.State | None = None
    price: Annotated[
        inventory.PriceState | None,
        Field(description="review: more than one product fits, and the user must choose"),
    ] = None
    sort: inventory.SortKey = "value"
    descending: bool = True
    limit: Limit = 15


class FindAdvice(_Input):
    text: Annotated[str, Field(max_length=100, description="Name, number or set")] = ""
    game: str | None = None
    category: Category | None = None
    min_gain: Amount | None = None
    max_loss: Amount | None = None
    sort: recommendations.SortKey = "score"
    limit: Limit = 10


class OneCard(_Input):
    card_id: UUID


class Budget(_Input):
    budget: Amount
    currency: Annotated[Currency | None, Field(description="The user's own when left out")] = None


class OneSubmission(_Input):
    submission_id: UUID


class GradeShare(_Input):
    grade: Annotated[Decimal, Field(ge=1, le=10)]
    share: Annotated[Decimal, Field(gt=0, le=1, description="0.7 is 70% of the cards")]


class PossibleGrades(OneSubmission):
    shares: Annotated[list[GradeShare], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def check(self) -> "PossibleGrades":
        if len({item.grade for item in self.shares}) != len(self.shares):
            raise ValueError("each grade can be there once")
        if sum(item.share for item in self.shares) != 1:
            raise ValueError("the shares must add up to 1")
        return self


@dataclass(frozen=True)
class Lookup[Input: _Input]:
    name: LookupName
    description: str
    input: type[Input]
    run: Callable[[Session, Actor, Input], Any]

    def tool(self) -> Tool:
        return Tool(self.name, self.description, self.input.model_json_schema())

    def __call__(self, session: Session, actor: Actor, arguments: Any) -> str:
        try:
            wanted = self.input.model_validate_json(json.dumps(arguments))
            found = self.run(session, actor, wanted)
        except ValidationError as error:
            problems = [
                f"{'.'.join(map(str, item['loc']))}: {item['msg']}" for item in error.errors()
            ]
            raise LookupFailedError("; ".join(problems)) from error
        except AppError as error:
            raise LookupFailedError(error.message) from error
        text = json.dumps(found, ensure_ascii=False, separators=(",", ":"))
        if len(text) > MAX_RESULT:
            raise LookupFailedError("The result is too long. Ask for less.")
        return text


def _dump(value: BaseModel, *leave_out: str) -> dict[str, Any]:
    return value.model_dump(mode="json", exclude=set(leave_out), warnings=False)


def _card(card: CardOut) -> dict[str, Any]:
    printing, copy = card.card, card.copy_info
    shown = {
        "id": str(card.id),
        "name": printing.name,
        "number": printing.number,
        "set": printing.set_name or printing.set_code,
        "game": card.game_name,
        "language": printing.language,
        "rarity": printing.rarity,
        "artwork": printing.artwork,
        "detail": printing.detail,
        "sealed": printing.kind == "sealed",
        "condition": copy.condition,
        "grade": f"{copy.grading_company} {copy.grade or copy.grade_label}"
        if copy.grading_company
        else None,
        "collection": card.collection_name,
        "paid": f"{plain(copy.price)} {copy.currency}" if copy.price is not None else None,
        "estimate": f"{plain(card.estimate.amount.quantize(Decimal('0.01')))} "
        f"{card.estimate.currency}"
        if card.estimate
        else None,
        "estimate_seen": card.estimate.seen_at.date().isoformat() if card.estimate else None,
    }
    return {name: value for name, value in shown.items() if value not in ("", False)}


def _advice(found: CardAdvice) -> dict[str, Any]:
    return _dump(found, "method")


def _opportunity(found: OpportunityOut) -> dict[str, Any]:
    return {"card": _card(found.card), "copies": found.copies, **_advice(found.result)}


def _overview(session: Session, actor: Actor, _: Nothing) -> Any:
    return _dump(get_portfolio(actor, session, CardFilter()))


def _value_over_time(session: Session, actor: Actor, wanted: Period) -> Any:
    found = get_value_over_time(actor, session, CardFilter(), wanted.days)
    first, last = (found.points[0], found.points[-1]) if found.points else (None, None)
    return _dump(found, "points") | {
        "start": _dump(first) if first else None,
        "now": _dump(last) if last else None,
        "change": _signed(last.amount - first.amount) if first and last else None,
        "lowest": _dump(min(found.points, key=lambda point: point.amount)) if first else None,
        "highest": _dump(max(found.points, key=lambda point: point.amount)) if first else None,
    }


def _signed(amount: Result) -> str:
    return plain(amount.quantize(Decimal("0.01")))


def _price_changes(session: Session, actor: Actor, wanted: Period) -> Any:
    return _dump(get_movers(actor, session, CardFilter(), wanted.days))


def _find_cards(session: Session, actor: Actor, wanted: FindCards) -> Any:
    query = CardQuery(q=wanted.text, **wanted.model_dump(exclude={"text"}))
    page = list_cards(query, actor, session, get_settings())
    return {"total": page.total, "cards": [_card(card) for card in page.items]}


def _find_advice(session: Session, actor: Actor, wanted: FindAdvice) -> Any:
    query = OpportunityQuery(q=wanted.text, **wanted.model_dump(exclude={"text"}))
    page = list_opportunities(query, actor, session)
    return {
        "total": page.total,
        "printings_by_category": page.counts,
        "cards": [_opportunity(item) for item in page.items],
    }


def _one_card(session: Session, actor: Actor, wanted: OneCard) -> Any:
    card = get_card(wanted.card_id, actor, session)
    price = get_price(wanted.card_id, actor, session)
    recorded = list_sales(wanted.card_id, actor, session)
    found: dict[str, Any] = {
        "card": _card(card),
        "price": _dump(price, "product", "converted", "history", "candidates"),
        "recorded_sales": {
            "by_grade": [_dump(item) for item in recorded.summaries],
            "newest": [_dump(item, "id", "url") for item in recorded.items[:10]],
        },
    }
    try:
        grading = get_grading(wanted.card_id, actor, session)
    except NotGradableError:
        return found
    past = get_past_advice(wanted.card_id, actor, session)
    return found | {
        "advice_now": _advice(get_advice(wanted.card_id, actor, session)),
        "earlier_advice": [_dump(item, "method") for item in past[:5]],
        "grading": _dump(grading, "estimate", "sales"),
    }


def _plan(session: Session, actor: Actor, wanted: Budget) -> Any:
    currency = wanted.currency or cast(Currency, actor.user.preferences.currency)
    chosen = submissions.plan_budget(session, actor, wanted.budget, currency)
    costs = [item.advice.grading_cost or Decimal(0) for item in chosen]
    gains = [item.advice.expectation.versus_raw for item in chosen if item.advice.expectation]
    return {
        "currency": currency,
        "budget": plain(wanted.budget),
        "grading_cost": _signed(sum(costs, Decimal(0))),
        "left": _signed(wanted.budget - sum(costs, Decimal(0))),
        "expected_gain_with_the_users_odds": _signed(sum(gains, Decimal(0))),
        "total": len(chosen),
        "cards": [_opportunity(item) for item in with_cards(session, actor, chosen[:30])],
    }


def _submissions(session: Session, actor: Actor, _: Nothing) -> Any:
    left_out = ("notes", "tracking_out", "tracking_back")
    return {
        "submissions": [_dump(item, *left_out) for item in list_submissions(actor, session)],
        "share_of_10s_so_far": [_dump(item) for item in own_results(actor, session)],
    }


def _one_submission(session: Session, actor: Actor, wanted: OneSubmission) -> Any:
    page = get_submission(wanted.submission_id, actor, session)
    return {
        "submission": _dump(page.submission, "notes", "tracking_out", "tracking_back"),
        "cards": [
            _dump(item, "id", "card", "certification_number")
            | {"card": _card(item.card) if item.card else None}
            for item in page.items
        ],
    }


def _if_graded(session: Session, actor: Actor, wanted: PossibleGrades) -> Any:
    submission, gains = submissions.gains_if(
        session,
        actor,
        wanted.submission_id,
        {item.grade: item.share for item in wanted.shares},
    )
    known = [gain for gain in gains.values() if gain is not None]
    return {
        "currency": submission.currency,
        "cards": len(gains),
        "cards_with_known_values": len(known),
        "gain_against_selling_raw": _signed(sum(known, Decimal(0))) if known else None,
        "cards_that_would_lose": sum(gain < 0 for gain in known),
        "note": "Average for each card as if every card had these chances.",
    }


def _alerts(session: Session, actor: Actor, _: Nothing) -> Any:
    page = list_alerts(AlertQuery(limit=30), actor, session)
    return {
        "total": page.total,
        "alerts": [
            _dump(item, "id", "card") | {"card": _card(item.card) if item.card else None}
            for item in page.items
        ],
    }


LOOKUPS: tuple[Lookup[Any], ...] = (
    Lookup(
        "collection_overview",
        "Totals of the whole collection: estimated value, what was paid, unrealized gain, "
        "how many cards have a price, and the parts by type, game, list, set and rarity.",
        Nothing,
        _overview,
    ),
    Lookup(
        "collection_value_over_time",
        "How the estimated value of the cards that are owned today changed over a period.",
        Period,
        _value_over_time,
    ),
    Lookup(
        "price_changes",
        "The owned cards whose estimates rose and fell the most over a period.",
        Period,
        _price_changes,
    ),
    Lookup(
        "find_cards",
        "Search the owned cards and sealed products. Gives the ids that other lookups need. "
        "Each result is one physical copy.",
        FindCards,
        _find_cards,
    ),
    Lookup(
        "grading_advice",
        "The app's advice for ungraded cards, ranked, with reasons, costs and expected gain. "
        "Also counts all printings by category. Sort: score, gain, return on grading, needed "
        "(how little the top grade must sell for, against the raw value) or raw value.",
        FindAdvice,
        _find_advice,
    ),
    Lookup(
        "card_details",
        "Everything about one card: price changes as fractions, recorded sales, its grading "
        "calculation, the advice now and how the advice changed before.",
        OneCard,
        _one_card,
    ),
    Lookup(
        "plan_grading_budget",
        "Which cards to grade within a budget: the best expected gain after risk for each unit "
        "of cost. Only cards worth grading, with the user's own odds, can be in it.",
        Budget,
        _plan,
    ),
    Lookup(
        "submissions",
        "All grading submissions with their totals, and how many own cards came back as a 10.",
        Nothing,
        _submissions,
    ),
    Lookup(
        "submission_details",
        "The cards of one submission with cost, expected gain and result.",
        OneSubmission,
        _one_submission,
    ),
    Lookup(
        "submission_if_graded",
        "What a submission would bring against selling its cards raw, if they came back with "
        "the given shares of grades. For questions such as: what if most are a 9?",
        PossibleGrades,
        _if_graded,
    ),
    Lookup(
        "alerts",
        "The newest alerts: large price moves, targets reached, changed advice, silent sources.",
        Nothing,
        _alerts,
    ),
)
