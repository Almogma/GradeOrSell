"""Shared FastAPI dependencies."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from redis import Redis
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.identity.service import Actor, authenticate


def _db() -> Iterator[Session]:
    with session_scope() as session:
        yield session


# Function scope commits before the response is sent, so a client never sees success
# for a change that then failed to save.
Db = Annotated[Session, Depends(_db, scope="function")]
Config = Annotated[Settings, Depends(get_settings)]
RedisClient = Annotated[Redis, Depends(get_redis)]


def session_token(request: Request, settings: Config) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


SessionToken = Annotated[str | None, Depends(session_token)]


def _actor(db: Db, settings: Config, token: SessionToken) -> Actor:
    return authenticate(db, settings, token)


CurrentActor = Annotated[Actor, Depends(_actor, scope="function")]


def _admin(actor: CurrentActor) -> Actor:
    actor.require_admin()
    return actor


AdminActor = Annotated[Actor, Depends(_admin, scope="function")]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
