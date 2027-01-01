"""One summary for each day: what moved, and what is worth selling or grading."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, cast
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.money import Currency
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.daily_summary.models import DailySummary
from gradeorsell.modules.daily_summary.rules import (
    FRESH,
    PERIODS,
    Seen,
    choose_moves,
    choose_picks,
    is_due,
)
from gradeorsell.modules.daily_summary.values import Contents, Pick, PriceMove, Updates
from gradeorsell.modules.graded_sales.worth_list import WORTH
from gradeorsell.modules.identity.service import Actor, owner_of
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.notifications import service as notifications
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing import trends
from gradeorsell.modules.recommendations.rules import market_reasons
from gradeorsell.modules.selling import worth_list
from gradeorsell.modules.selling.worth import doubts_in
from gradeorsell.modules.selling.worth_list import Candidate

_REMEMBERED = timedelta(days=7)
"""What was on a list within these days is not new when it comes back."""
_KEPT = timedelta(days=30)
_ONE_AT_A_TIME = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")
_Listed = Literal["grading", "selling"]


def prepare(workspace_id: UUID, settings: Settings, *, now: datetime | None = None) -> bool:
    """Write the summary of today when it is due. Doing it again changes nothing."""
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        session.execute(_ONE_AT_A_TIME, {"key": f"summary:{workspace_id}"})
        now = now or utcnow()
        actor = owner_of(session, workspace_id)
        if not _is_wanted_now(session, actor, now) or _of_today(session, actor, now):
            return False
        earlier = session.scalars(
            select(DailySummary)
            .where(
                DailySummary.workspace_id == workspace_id,
                DailySummary.created_at > now - _REMEMBERED,
            )
            .order_by(DailySummary.day.desc())
        ).all()
        found = _write(session, actor, settings, earlier, now)
        if found is None:
            return False
        session.add(found)
        session.execute(
            delete(DailySummary).where(
                DailySummary.workspace_id == workspace_id, DailySummary.created_at < now - _KEPT
            )
        )
    return True


def to_send(session: Session, workspace_id: UUID, now: datetime) -> DailySummary | None:
    """That of today, as long as it is worth sending."""
    actor = owner_of(session, workspace_id)
    return _of_today(session, actor, now) if _is_wanted_now(session, actor, now) else None


def latest(session: Session, actor: Actor) -> DailySummary | None:
    return session.scalar(
        select(DailySummary)
        .where(DailySummary.workspace_id == actor.workspace_id)
        .order_by(DailySummary.day.desc())
        .limit(1)
    )


def _local(actor: Actor, now: datetime) -> datetime:
    return now.astimezone(ZoneInfo(actor.user.preferences.time_zone))


def _is_wanted_now(session: Session, actor: Actor, now: datetime) -> bool:
    wanted = notifications.settings_of(session, actor)
    return wanted.summary and is_due(_local(actor, now), wanted.summary_hour)


def _of_today(session: Session, actor: Actor, now: datetime) -> DailySummary | None:
    return session.get(DailySummary, (actor.workspace_id, _local(actor, now).date()))


def _write(
    session: Session,
    actor: Actor,
    settings: Settings,
    earlier: Sequence[DailySummary],
    now: datetime,
) -> DailySummary | None:
    """None when no card has a price, so that there is nothing to say."""
    currency = cast(Currency, actor.user.preferences.currency)
    min_value = notifications.settings_of(session, actor).min_value
    since = earlier[0].created_at if earlier else now - timedelta(days=1)
    moved = trends.moves_since(session, actor, since, PERIODS, currency, now)
    if not moved.priced:
        return None
    offers = worth_list.candidates(
        session, actor, settings, CardFilter(), currency, least=min_value
    )
    grading, selling = _to_grade(offers), _to_sell(offers)
    rates = currencies.latest(session)
    contents = Contents(
        since=since,
        prices_from=_old_prices(session, now),
        moves=choose_moves(
            [_seen(move, now) for move in moved.moves],
            min_value,
            cast(Currency, moved.currency),
        ),
        grading=choose_picks(
            grading,
            _printing,
            _told(earlier, "grading"),
            lambda item: _grade_pick(item, rates, currency),
            currency,
        ),
        selling=choose_picks(
            selling,
            _printing,
            _told(earlier, "selling"),
            lambda item: Pick(card_id=item.pick.row.item.card_id, amount=item.net or Decimal(0)),
            currency,
        ),
        updates=[
            Updates(kind=kind, count=count)
            for kind, count in notifications.updates_since(session, actor, since, now)
        ],
    )
    listed: dict[_Listed, list[Candidate]] = {"grading": grading, "selling": selling}
    return DailySummary(
        workspace_id=actor.workspace_id,
        day=_local(actor, now).date(),
        contents=contents.model_dump(mode="json"),
        listed={
            name: sorted({str(_printing(item)) for item in items}) for name, items in listed.items()
        },
        created_at=now,
    )


def _printing(item: Candidate) -> UUID:
    return item.pick.row.item.variant_id


def _told(earlier: Sequence[DailySummary], name: _Listed) -> set[UUID] | None:
    if not earlier:
        return None
    return {UUID(item) for summary in earlier for item in summary.listed[name]}


def _seen(move: trends.Move, now: datetime) -> Seen:
    return Seen(
        move=PriceMove(
            card_id=move.card_id,
            copies=move.copies,
            before=move.before,
            amount=move.amount,
            fraction=move.fraction,
        ),
        price=move.price,
        age_days=(now - move.seen_at).days,
        changes=move.changes,
    )


def _old_prices(session: Session, now: datetime) -> datetime | None:
    seen = [pricing.last_seen(session, provider) for provider in pricing.current_sources()]
    newest = max((item for item in seen if item), default=None)
    return newest if newest and now - newest > FRESH else None


def _to_sell(offers: Sequence[Candidate]) -> list[Candidate]:
    """Only a clear answer. What is to be considered stays on its page."""
    found = [item for item in offers if item.offer.state == "sell"]
    return sorted(found, key=lambda item: (-(item.net or Decimal(0)), item.pick.row.item.card_id))


def _to_grade(offers: Sequence[Candidate]) -> list[Candidate]:
    """What the page of cards worth grading leads with, without a doubt about the card or its
    raw price. What brings the most on average comes first."""
    found = [
        item
        for item in offers
        if item.pick.worth.verdict in WORTH
        and not item.pick.row.item.facts.has_major_defect
        and not doubts_in(market_reasons(item.pick.row.item.facts))
    ]

    def order(item: Candidate) -> tuple[bool, Decimal, UUID]:
        average = item.pick.worth.average
        return average is None, -(average or Decimal(0)), item.pick.row.item.card_id

    return sorted(found, key=order)


def _grade_pick(item: Candidate, rates: Rates, currency: Currency) -> Pick:
    """With the highest grade whose price is sure."""
    row = item.pick.row
    price = next(price for price in row.prices if price.pays and price.is_sure)
    gain = rates.convert(price.versus_raw or Decimal(0), row.item.currency, currency)
    return Pick(
        card_id=row.item.card_id,
        amount=gain or Decimal(0),
        grade=f"{row.item.company} {price.grade.normalize():f}",
    )
