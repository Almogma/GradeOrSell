"""A forgotten password is replaced through a link that goes to the email of the account."""

import json
from uuid import UUID

from redis import Redis
from sqlalchemy.orm import Session

from gradeorsell.core import links
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.errors import LinkExpiredError, NotFoundError
from gradeorsell.core.security import hash_token
from gradeorsell.modules.identity import service
from gradeorsell.modules.identity.models import User
from gradeorsell.modules.identity.passwords import require_strong
from gradeorsell.modules.messaging import texts
from gradeorsell.modules.messaging.channels import EmailChannel

SEND_TASK = "identity.send_password_link"
_LINK_SECONDS = 3600


def send(settings: Settings, redis: Redis, email: str) -> None:
    """Runs in the background, so how long it takes does not tell whether there is an account."""
    if not settings.has_email:
        return
    with session_scope() as session:
        try:
            user = service.user_with_email(session, email)
        except NotFoundError:
            return
        if not user.is_active:
            return
        address, locale = user.email, user.preferences.locale
        subject = json.dumps([str(user.id), hash_token(user.password_hash)])
    token = links.issue(redis, "password", subject, seconds=_LINK_SECONDS)
    # After the "#", so that the browser never sends it to a server or a log.
    url = f"{settings.public_origin}/reset-password#{token}"
    EmailChannel(settings).send(address, texts.new_password(locale, url))


def use(session: Session, redis: Redis, token: str, new: str) -> UUID:
    """Return whose password was replaced."""
    subject = links.look_up(redis, "password", token)
    if subject is None:
        raise LinkExpiredError
    user_id, password_then = json.loads(subject)
    user = session.get(User, UUID(user_id))
    # A link from before the last change of the password is worthless, even within its hour.
    if user is None or not user.is_active or hash_token(user.password_hash) != password_then:
        raise LinkExpiredError
    # Before the link is used up, because it works only once.
    require_strong(new, user.email, user.display_name)
    if links.redeem(redis, "password", token) is None:
        raise LinkExpiredError
    service.set_password(session, user, new)
    return user.id
