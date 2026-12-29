"""Keeps the requests to a source under what it allows, for all processes of the server."""

from datetime import datetime

from redis import Redis

PER_HOUR, PER_DAY = 190, 580
"""The source allows 200 and 600. A few are left for counting that differs."""
FOR_PEOPLE = 40, 80
"""Of these, what the background work leaves for somebody who presses a button."""


class SpentError(Exception):
    """No more requests now."""


class Budget:
    def __init__(self, redis: Redis, source: str, *, is_background: bool) -> None:
        self._redis = redis
        self._prefix = f"gos:quota:{source}"
        kept_hour, kept_day = FOR_PEOPLE if is_background else (0, 0)
        self._per_hour, self._per_day = PER_HOUR - kept_hour, PER_DAY - kept_day

    def spend(self, now: datetime) -> None:
        """Before each request, because one that fails counts at the source too."""
        if self._redis.exists(f"{self._prefix}:wait"):
            raise SpentError
        for key, limit, seconds in (
            (f"{self._prefix}:{now:%Y-%m-%dT%H}", self._per_hour, 2 * 3600),
            (f"{self._prefix}:{now:%Y-%m-%d}", self._per_day, 2 * 24 * 3600),
        ):
            used = int(str(self._redis.incr(key)))
            self._redis.expire(key, seconds)
            if used > limit:
                self._redis.decr(key)
                raise SpentError

    def wait(self, seconds: int) -> None:
        """The source asked for a pause."""
        self._redis.set(f"{self._prefix}:wait", "1", ex=max(1, min(seconds, 24 * 3600)))
