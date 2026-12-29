"""Where users get their alerts outside the application, and sending them there."""

import json
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID

import structlog
from cryptography.fernet import InvalidToken
from pydantic import SecretStr
from redis import Redis
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import NoResultFound
from sqlalchemy.orm import Session

from gradeorsell.core import links, web_push
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.encryption import decrypt, encrypt, encrypt_again
from gradeorsell.core.errors import AppError, LinkExpiredError, NotFoundError
from gradeorsell.core.security import hash_token
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK
from gradeorsell.modules.daily_summary import service as daily_summary
from gradeorsell.modules.daily_summary.values import Contents
from gradeorsell.modules.identity.models import User
from gradeorsell.modules.identity.service import Actor, member_of
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.messaging import texts
from gradeorsell.modules.messaging.channels import (
    AddressGoneError,
    ChannelError,
    ChannelName,
    PushChannel,
    TelegramChannel,
    enabled_channels,
)
from gradeorsell.modules.messaging.models import Destination
from gradeorsell.modules.messaging.values import Message
from gradeorsell.modules.notifications import service as notifications
from gradeorsell.modules.notifications.models import Alert
from gradeorsell.modules.notifications.values import DETAILS, Kind
from gradeorsell.modules.plans import service as plans

log = structlog.get_logger("gradeorsell.messaging")

CONFIRM_EMAIL_TASK = "messaging.confirm_email"
_EMAIL_LINK_SECONDS = 24 * 3600
_TELEGRAM_LINK_SECONDS = 15 * 60
_TOO_OLD = timedelta(days=3)
"""Alerts from before an outage of a channel that lasted longer are only in the application."""
_MOST_DESTINATIONS = 20
type _Deliver = Callable[[Session, Destination], bool]


class ChannelOffError(AppError):
    status = 409
    code = "channel_off"
    message = "This way of sending messages is not set up on this server."


class UnusableSubscriptionError(AppError):
    code = "unusable_subscription"
    message = "This browser's push service is not supported."


class TooManyDestinationsError(AppError):
    status = 409
    code = "too_many_destinations"
    message = "Remove a device first."


class NotDeliveredError(AppError):
    status = 502
    code = "not_delivered"
    message = "The message could not be sent."


# --- Destinations


def destinations(session: Session, actor: Actor) -> Sequence[Destination]:
    return session.scalars(
        select(Destination)
        .where(Destination.user_id == actor.user.id)
        .order_by(Destination.created_at, Destination.id)
    ).all()


def _add(
    session: Session,
    settings: Settings,
    actor: Actor,
    channel: ChannelName,
    address: str,
    label: str,
    *,
    known_by: str | None = None,
) -> None:
    """The same address again replaces what is known about it."""
    plans.require_feature(session, actor, "messages")
    address_hash = hash_token(known_by or address)
    known = destinations(session, actor)
    if len(known) >= _MOST_DESTINATIONS and address_hash not in {
        item.address_hash for item in known
    }:
        raise TooManyDestinationsError
    details = {"encrypted_address": encrypt(settings.secrets_key, address), "label": label}
    session.execute(
        insert(Destination)
        .values(
            workspace_id=actor.workspace_id,
            user_id=actor.user.id,
            channel=channel,
            address_hash=address_hash,
            **details,
        )
        .on_conflict_do_update(index_elements=["user_id", "channel", "address_hash"], set_=details)
    )
    audit.record(
        session, "messages.turned_on", actor_user_id=actor.user.id, details={"channel": channel}
    )


def _get(session: Session, actor: Actor, destination_id: UUID) -> Destination:
    found = session.scalar(
        select(Destination).where(
            Destination.id == destination_id, Destination.user_id == actor.user.id
        )
    )
    if found is None:
        raise NotFoundError
    return found


def remove(session: Session, actor: Actor, destination_id: UUID) -> None:
    found = _get(session, actor, destination_id)
    session.delete(found)
    audit.record(
        session,
        "messages.turned_off",
        actor_user_id=actor.user.id,
        details={"channel": found.channel},
    )


def add_browser(
    session: Session,
    settings: Settings,
    actor: Actor,
    subscription: web_push.Subscription,
    label: str,
) -> None:
    if not web_push.is_usable(subscription):
        raise UnusableSubscriptionError
    address = json.dumps(asdict(subscription), sort_keys=True)
    # The keys of a browser can change while its place at the push service stays.
    _add(session, settings, actor, "push", address, label, known_by=subscription.endpoint)


# --- Email: a link proves that the address of the account is really the user's


def send_email_link(settings: Settings, redis: Redis, workspace_id: UUID, user_id: UUID) -> None:
    channel = enabled_channels(settings).get("email")
    if channel is None:
        return
    with session_scope() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        address, locale = user.email, user.preferences.locale
    subject = json.dumps([str(workspace_id), str(user_id), address])
    token = links.issue(redis, "email", subject, seconds=_EMAIL_LINK_SECONDS)
    url = f"{settings.public_origin}/confirm-email#{token}"
    channel.send(address, texts.confirm_email(locale, url))


def confirm_email(session: Session, settings: Settings, redis: Redis, token: str) -> None:
    """The link can be opened on a device that is not signed in."""
    subject = links.redeem(redis, "email", token)
    if subject is None:
        raise LinkExpiredError
    workspace_id, user_id, address = json.loads(subject)
    actor = _acting_for(session, workspace_id, user_id)
    _add(session, settings, actor, "email", address, address)


def _acting_for(session: Session, workspace_id: str, user_id: str) -> Actor:
    bind_workspace(session, UUID(workspace_id))
    try:
        return member_of(session, UUID(workspace_id), UUID(user_id))
    except NoResultFound:
        # The account was deleted after the link was made.
        raise LinkExpiredError from None


# --- Telegram: the user opens a link, and the bot learns the chat


def telegram_link(settings: Settings, redis: Redis, actor: Actor) -> str:
    if not settings.has_telegram:
        raise ChannelOffError
    try:
        bot = TelegramChannel(settings).bot_name()
    except ChannelError as error:
        raise NotDeliveredError from error
    subject = json.dumps([str(actor.workspace_id), str(actor.user.id)])
    token = links.issue(redis, "telegram", subject, seconds=_TELEGRAM_LINK_SECONDS)
    return f"https://t.me/{bot}?start={token}"


def collect_telegram_chats(settings: Settings, redis: Redis) -> int:
    """Everybody who pressed Start since the last time, whoever asks. Telegram answers only one
    such question at a time, so a second one right after the first does nothing."""
    if not settings.has_telegram or not redis.set("gos:telegram:collecting", "1", nx=True, ex=30):
        return 0
    found = 0
    try:
        for token, chat in TelegramChannel(settings).started_chats():
            subject = links.redeem(redis, "telegram", token)
            if subject is None:
                continue
            with suppress(TooManyDestinationsError, LinkExpiredError), session_scope() as session:
                actor = _acting_for(session, *json.loads(subject))
                _add(session, settings, actor, "telegram", chat, "")
                found += 1
    except ChannelError as error:
        log.warning("telegram_not_asked", reason=str(error))
    finally:
        redis.delete("gos:telegram:collecting")
    return found


# --- Another server key


def change_key(session: Session, workspace_id: UUID, old: SecretStr, new: SecretStr) -> None:
    """Email and Telegram continue. Browsers signed up with the old key, so they do it again."""
    bind_workspace(session, workspace_id)
    for found in session.scalars(select(Destination)):
        if found.channel == "push":
            session.delete(found)
        else:
            found.encrypted_address = encrypt_again(old, new, found.encrypted_address)
    session.flush()


# --- Sending


def public_push_key(settings: Settings) -> str:
    return PushChannel(settings).public_key


def send_test(session: Session, settings: Settings, actor: Actor, destination_id: UUID) -> None:
    destination = _get(session, actor, destination_id)
    message = texts.test(actor.user.preferences.locale, f"{settings.public_origin}/alerts")
    was_sent = _send(session, settings, destination, message, utcnow())
    if not was_sent:
        # The error rolls the request back; what was learned about the address must survive it.
        session.commit()
        raise NotDeliveredError


def send_alerts(workspace_id: UUID, settings: Settings, *, now: datetime | None = None) -> int:
    """Send what is new to every destination. Return how many messages went out.

    Each destination remembers the newest alert it got.
    """
    now = now or utcnow()

    def deliver(session: Session, destination: Destination) -> bool:
        since = max(destination.told_until, now - _TOO_OLD)
        alerts = notifications.unread_since(session, workspace_id, since)
        if not alerts:
            return False
        actor = member_of(session, workspace_id, destination.user_id)
        message = _message_of(session, actor, alerts, settings)
        was_sent = _send(session, settings, destination, message, now)
        if was_sent:
            destination.told_until = alerts[-1].created_at
        return was_sent

    return _send_everywhere(workspace_id, deliver)


def send_summary(workspace_id: UUID, settings: Settings, *, now: datetime | None = None) -> int:
    """Send the summary of today to every destination that does not have it yet."""
    now = now or utcnow()

    def deliver(session: Session, destination: Destination) -> bool:
        summary = daily_summary.to_send(session, workspace_id, now)
        if summary is None or destination.summary_day == summary.day:
            return False
        actor = member_of(session, workspace_id, destination.user_id)
        contents = Contents.model_validate(summary.contents)
        cards = inventory.get_many(session, actor, contents.card_ids)
        message = texts.summary(
            actor.user.preferences.locale,
            contents,
            {card.id: _name_of(card) for card in cards},
            now,
            f"{settings.public_origin}/daily-summary",
        )
        was_sent = _send(session, settings, destination, message, now)
        if was_sent:
            destination.summary_day = summary.day
        return was_sent

    return _send_everywhere(workspace_id, deliver)


def _send_everywhere(workspace_id: UUID, deliver: _Deliver) -> int:
    """Each destination is its own transaction. So one that fails is tried again by the next
    run and holds up no other. A crash between the sending and the saving repeats a message;
    none is lost.
    """
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        if not plans.includes(session, workspace_id, "messages"):
            return 0
        waiting = session.scalars(select(Destination.id)).all()
    return sum(_send_one(workspace_id, item, deliver) for item in waiting)


def _send_one(workspace_id: UUID, destination_id: UUID, deliver: _Deliver) -> bool:
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        destination = session.scalar(
            select(Destination)
            .where(Destination.id == destination_id)
            .with_for_update(skip_locked=True)
        )
        return destination is not None and deliver(session, destination)


def _message_of(
    session: Session, actor: Actor, alerts: Sequence[Alert], settings: Settings
) -> Message:
    # The newest matter most, and are read first.
    shown = alerts[: -texts.MOST_LINES - 1 : -1]
    ids = list({item.owned_card_id for item in shown if item.owned_card_id})
    names = {card.id: _name_of(card) for card in inventory.get_many(session, actor, ids)}
    news = [
        (
            names[item.owned_card_id] if item.owned_card_id else "",
            DETAILS[cast(Kind, item.kind)].model_validate(item.details),
        )
        for item in shown
    ]
    url = f"{settings.public_origin}/alerts"
    return texts.alerts(actor.user.preferences.locale, news, len(alerts), url)


def _name_of(card: OwnedCard) -> str:
    definition = card.variant.definition
    artwork = card.variant.artwork
    parts = (
        definition.name,
        definition.number,
        "" if artwork == STANDARD_ARTWORK else artwork,
    )
    return " ".join(part for part in parts if part)


def _send(
    session: Session, settings: Settings, destination: Destination, message: Message, now: datetime
) -> bool:
    name = cast(ChannelName, destination.channel)
    channel = enabled_channels(settings).get(name)
    if channel is None:
        return False
    try:
        channel.send(decrypt(settings.secrets_key, destination.encrypted_address), message)
    except AddressGoneError:
        log.info("destination_gone", channel=name)
        session.delete(destination)
        return False
    except (ChannelError, InvalidToken) as error:
        # The second one means that the server's secret has changed.
        log.warning("message_not_sent", channel=name, reason=str(error))
        destination.failed_at = now
        return False
    destination.last_sent_at, destination.failed_at = now, None
    return True
