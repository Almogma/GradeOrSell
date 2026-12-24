"""Fixed-window rate limits in Redis."""

import hashlib
from dataclasses import dataclass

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
