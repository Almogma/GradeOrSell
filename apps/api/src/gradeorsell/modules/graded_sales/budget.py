"""Keeps the requests to a source under what it allows, for all processes of the server."""

from datetime import datetime

from redis import Redis

_KEPT = 2 * 24 * 3600
"""Seconds that a count is kept."""


class SpentError(Exception):
    """No more requests now."""


class Budget:
    def __init__(self, redis: Redis, source: str, *, per_hour: int, per_day: int) -> None:
        self._redis = redis
        self._prefix = f"gos:quota:{source}"
        self._per_hour, self._per_day = per_hour, per_day

    def spend(self, now: datetime) -> None:
        """Before each request, because one that fails counts at the source too."""
        if self._redis.exists(f"{self._prefix}:wait"):
            raise SpentError
        for key, limit in self._limits(now):
            used = int(str(self._redis.incr(key)))
            self._redis.expire(key, _KEPT)
            if used > limit:
                self._redis.decr(key)
                raise SpentError

    def require(self, requests: int, now: datetime) -> None:
        """For work that is of no use when it stops half way. It spends nothing."""
        if self._redis.exists(f"{self._prefix}:wait"):
            raise SpentError
        for key, limit in self._limits(now):
            if int(str(self._redis.get(key) or 0)) + requests > limit:
                raise SpentError

    def _limits(self, now: datetime) -> tuple[tuple[str, int], tuple[str, int]]:
        return (
            (f"{self._prefix}:{now:%Y-%m-%dT%H}", self._per_hour),
            (f"{self._prefix}:{now:%Y-%m-%d}", self._per_day),
        )

    def wait(self, seconds: int) -> None:
        """The source asked for a pause."""
        self._redis.set(f"{self._prefix}:wait", "1", ex=max(1, min(seconds, 24 * 3600)))
