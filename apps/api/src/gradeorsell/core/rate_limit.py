"""Limits in Redis: how often within a time, and how many at once."""

import hashlib
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from uuid import uuid4

from redis import Redis
from redis.exceptions import RedisError

from gradeorsell.core.errors import RateLimitedError, ServiceUnavailableError

# One script, so a counter can never be left without an expiry.
_HIT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


@dataclass(frozen=True)
class Limit:
    name: str
    max_hits: int
    window_seconds: int


def enforce(redis: Redis, limit: Limit, subject: str) -> None:
    """Count one attempt. Fails closed: these limits protect sign-in."""
    digest = hashlib.sha256(subject.encode()).hexdigest()[:32]
    key = f"gos:rate:{limit.name}:{digest}"
    try:
        count, ttl = redis.eval(_HIT, 1, key, limit.window_seconds)
    except RedisError as error:
        raise ServiceUnavailableError from error
    if int(count) > limit.max_hits:
        raise RateLimitedError(retry_after=max(int(ttl), 1))


# Those that never came back, for example because the process died, are dropped by their age.
_ENTER = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1] - ARGV[2])
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[1], ARGV[4])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""
LONGEST = 60
"""Seconds. Longer than anything that is limited this way takes."""


@contextmanager
def one_of_few(redis: Redis, name: str, most: int, subject: str) -> Iterator[None]:
    """Refuse what would be more than so many at once. Without Redis nothing is refused: this keeps
    the application quick, and protects no secret."""
    digest = hashlib.sha256(subject.encode()).hexdigest()[:32]
    key, mine = f"gos:busy:{name}:{digest}", uuid4().hex
    try:
        is_free = redis.eval(_ENTER, 1, key, time.time(), LONGEST, most, mine)
    except RedisError:
        is_free = 1
    if not is_free:
        raise RateLimitedError(retry_after=1)
    try:
        yield
    finally:
        with suppress(RedisError):
            redis.zrem(key, mine)
