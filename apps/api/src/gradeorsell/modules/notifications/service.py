"""Checks a workspace for changes that its owner should know about."""

from collections.abc import Collection, Sequence
from datetime import datetime
from decimal import Decimal
from typing import cast
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.money import Currency
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.service import Actor, owner_of
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.service import CardFilter
from gradeorsell.modules.notifications.models import Alert, AlertPreferences
from gradeorsell.modules.notifications.rules import PERIOD, is_news, price_move
from gradeorsell.modules.notifications.values import (
    AdviceChange,
    AlertSettings,
    Details,
    Kind,
    PriceMove,
    SilentSource,
)
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.models import PriceMatch, PriceProduct
from gradeorsell.modules.recommendations import past
from gradeorsell.modules.recommendations import service as recommendations

_ONE_AT_A_TIME = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")


def check(workspace_id: UUID, *, now: datetime | None = None) -> int:
    """Return how many alerts were added.

    All of it is one transaction that compares with what earlier checks left. So a check
    that dies leaves nothing behind, and one that runs twice adds nothing the second time.
    """
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        session.execute(_ONE_AT_A_TIME, {"key": f"alerts:{workspace_id}"})
        # After the wait, so that a later check never adds an earlier alert.
        now = now or utcnow()
        actor = owner_of(session, workspace_id)
        wanted = settings_of(session, actor)
        found = [
            *_price_alerts(session, actor, wanted, now),
            *_advice_alerts(session, actor, wanted, now),
            *_source_alerts(session, actor, wanted, now),
        ]
        session.add_all(found)
    return len(found)


def _alert(
    actor: Actor,
    kind: Kind,
    details: Details,
    now: datetime,
    *,
    card_id: UUID | None = None,
    variant_id: UUID | None = None,
) -> Alert:
    return Alert(
        workspace_id=actor.workspace_id,
        kind=kind,
        owned_card_id=card_id,
        variant_id=variant_id,
        details=details.model_dump(mode="json"),
        created_at=now,
    )


def _price_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    if not wanted.prices:
        return []
    owned = session.execute(
        select(OwnedCard.variant_id, OwnedCard.id, PriceProduct)
        .join(PriceMatch, pricing.is_match_of_copy())
        .join(PriceMatch.product)
        .where(
            OwnedCard.workspace_id == actor.workspace_id,
            OwnedCard.grading_company.is_(None),
            PriceProduct.amount > 0,
        )
        .ext(distinct_on(OwnedCard.variant_id))
        .order_by(OwnedCard.variant_id, OwnedCard.created_at, OwnedCard.id)
    ).all()
    weekly = history.recent_changes(session, [row[2] for row in owned], [PERIOD.days], now)
    told = _last_told_prices(session, actor, now)
    alerts = []
    for variant_id, card_id, product in owned:
        amount = product.amount
        if amount is None:
            continue
        # What the user was told last is the price to compare with, not the one before it.
        last = told.get(variant_id)
        change = weekly.get(product.id, {}).get(PERIOD.days)
        if last is not None and last.currency == product.currency:
            before = last.amount
        elif change is not None:
            before = amount / (1 + change)
        else:
            continue
        fraction = price_move(before, amount, wanted)
        if fraction is None:
            continue
        details = PriceMove(
            before=before.quantize(Decimal("0.0001")),
            amount=amount,
            currency=product.currency,
            fraction=fraction,
        )
        alerts.append(_alert(actor, "price", details, now, card_id=card_id, variant_id=variant_id))
    return alerts


def _last_told_prices(session: Session, actor: Actor, now: datetime) -> dict[UUID, PriceMove]:
    return {
        variant_id: PriceMove.model_validate(details)
        for variant_id, details in session.execute(
            select(Alert.variant_id, Alert.details)
            .where(
                Alert.workspace_id == actor.workspace_id,
                Alert.kind == "price",
                Alert.created_at > now - PERIOD,
            )
            .ext(distinct_on(Alert.variant_id))
            .order_by(Alert.variant_id, Alert.id.desc())
        )
        if variant_id is not None
    }


def _advice_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    currency = cast(Currency, actor.user.preferences.currency)
    found, _ = recommendations.search(
        session, actor, recommendations.Wanted(cards=CardFilter()), currency, sort="score"
    )
    # Past advice is kept also when alerts about it are off.
    changed = past.record(session, actor, found, now)
    return [
        _alert(
            actor,
            "advice",
            AdviceChange(before=item.before, now=item.now.advice.category),
            now,
            card_id=item.now.card_id,
            variant_id=item.now.variant_id,
        )
        for item in changed
        if wanted.advice and is_news(item.now.advice.category)
    ]


def _source_alerts(
    session: Session, actor: Actor, wanted: AlertSettings, now: datetime
) -> list[Alert]:
    """One for each time that the price source stops, not one for each check."""
    if not wanted.sources:
        return []
    return [
        alert
        for provider in pricing.current_sources()
        if (alert := _source_alert(session, actor, provider, now))
    ]


def _source_alert(session: Session, actor: Actor, provider: str, now: datetime) -> Alert | None:
    last_seen = pricing.last_seen(session, provider)
    if last_seen is None or now - last_seen <= pricing.SILENT_AFTER:
        return None
    details = SilentSource(provider=provider, last_seen=last_seen)
    was_told = session.scalar(
        select(Alert.id)
        .where(
            Alert.workspace_id == actor.workspace_id,
            Alert.kind == "source",
            Alert.details == details.model_dump(mode="json"),
        )
        .limit(1)
    )
    return None if was_told else _alert(actor, "source", details, now)


def settings_of(session: Session, actor: Actor) -> AlertSettings:
    saved = session.get(AlertPreferences, actor.workspace_id)
    return AlertSettings.model_validate(saved.inputs) if saved else AlertSettings()


def save_settings(session: Session, actor: Actor, wanted: AlertSettings) -> None:
    actor.require_editor()
    inputs = wanted.model_dump(mode="json")
    values = {"inputs": inputs, "updated_at": utcnow()}
    session.execute(
        insert(AlertPreferences)
        .values(workspace_id=actor.workspace_id, **values)
        .on_conflict_do_update(index_elements=["workspace_id"], set_=values)
    )
    audit.record(session, "alerts.settings_changed", actor_user_id=actor.user.id, details=inputs)


def search(
    session: Session, actor: Actor, *, kind: Kind | None, only_unread: bool, limit: int, offset: int
) -> tuple[Sequence[Alert], int]:
    conditions = [Alert.workspace_id == actor.workspace_id]
    if kind is not None:
        conditions.append(Alert.kind == kind)
    if only_unread:
        conditions.append(Alert.read_at.is_(None))
    total = session.scalar(select(func.count()).select_from(Alert).where(*conditions)) or 0
    alerts = session.scalars(
        select(Alert)
        .where(*conditions)
        .order_by(Alert.created_at.desc(), Alert.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return alerts, total


def unread_since(session: Session, workspace_id: UUID, moment: datetime) -> Sequence[Alert]:
    """From the oldest."""
    return session.scalars(
        select(Alert)
        .where(
            Alert.workspace_id == workspace_id,
            Alert.read_at.is_(None),
            Alert.created_at > moment,
        )
        .order_by(Alert.created_at, Alert.id)
    ).all()


def count_unread(session: Session, actor: Actor) -> int:
    return search(session, actor, kind=None, only_unread=True, limit=0, offset=0)[1]


def mark_read(session: Session, actor: Actor, alert_ids: Collection[UUID] | None) -> None:
    """The given alerts, or all of them."""
    actor.require_editor()
    statement = update(Alert).where(
        Alert.workspace_id == actor.workspace_id, Alert.read_at.is_(None)
    )
    if alert_ids is not None:
        statement = statement.where(Alert.id.in_(alert_ids))
    session.execute(statement.values(read_at=utcnow()))
