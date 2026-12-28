"""Tells users by email when the way into their account changed, so that they notice a thief."""

from typing import Literal
from uuid import UUID

import structlog
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError

from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.queue import Enqueue
from gradeorsell.modules.identity.models import User
from gradeorsell.modules.messaging import texts
from gradeorsell.modules.messaging.channels import EmailChannel

log = structlog.get_logger("gradeorsell.identity")

SEND_TASK = "identity.send_notice"
Change = Literal["password", "two_factor_off"]


def announce(enqueue: Enqueue, settings: Settings, user_id: UUID, change: Change) -> None:
    """The change itself counts more than the message, so a broken queue does not stop it."""
    if not settings.has_email:
        return
    try:
        enqueue(SEND_TASK, str(user_id), change)
    except (OperationalError, RedisError):
        log.warning("notice_not_queued", change=change)


def send(settings: Settings, user_id: UUID, change: Change) -> None:
    if not settings.has_email:
        return
    with session_scope() as session:
        user = session.get(User, user_id)
        if user is None:
            return
        address, locale = user.email, user.preferences.locale
    url = f"{settings.public_origin}/settings"
    EmailChannel(settings).send(address, texts.account_changed(locale, change, url))
