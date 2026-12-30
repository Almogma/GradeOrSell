"""One-time secrets for links that prove who follows them. Kept in Redis until they expire."""

from typing import Literal, cast

from redis import Redis
from redis.exceptions import RedisError

from gradeorsell.core.errors import ServiceUnavailableError
from gradeorsell.core.security import hash_token, new_session_token

Purpose = Literal["password", "email", "telegram"]


def _key(purpose: Purpose, token: str) -> str:
    return f"gos:link:{purpose}:{hash_token(token)}"


def issue(redis: Redis, purpose: Purpose, subject: str, *, seconds: int) -> str:
    """Only the hash is stored, so what is in Redis opens nothing."""
    token = new_session_token()
    try:
        redis.set(_key(purpose, token), subject, ex=seconds)
    except RedisError as error:
        raise ServiceUnavailableError from error
    return token


def look_up(redis: Redis, purpose: Purpose, token: str) -> str | None:
    """What the link stands for. It keeps working."""
    try:
        return cast(str | None, redis.get(_key(purpose, token)))
    except RedisError as error:
        raise ServiceUnavailableError from error


def redeem(redis: Redis, purpose: Purpose, token: str) -> str | None:
    """What the link stands for, once. None when it is unknown, used or expired."""
    try:
        return cast(str | None, redis.getdel(_key(purpose, token)))
    except RedisError as error:
        raise ServiceUnavailableError from error
