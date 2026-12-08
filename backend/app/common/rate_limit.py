"""Fixed-window rate limiting backed by Redis (PRD §13 abuse protection).

Limits use the "N/unit" syntax from settings, e.g. "10/minute". Counters live in
Redis so every API container shares them (stateless API, NFR-SCAL-01).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Protocol

from redis.asyncio import Redis

from app.domain.errors import RateLimitedError

_UNIT_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
_LIMIT_PATTERN = re.compile(r"^\s*(\d+)\s*/\s*(second|minute|hour|day)\s*$")


@dataclass(frozen=True, slots=True)
class RateLimit:
    count: int
    window_s: int

    @classmethod
    def parse(cls, spec: str) -> RateLimit:
        """Parse "N/unit". Raises ValueError on bad input (caught at startup)."""
        match = _LIMIT_PATTERN.fullmatch(spec)
        if match is None or int(match.group(1)) < 1:
            raise ValueError(f"Invalid rate limit: {spec!r}")
        return cls(count=int(match.group(1)), window_s=_UNIT_SECONDS[match.group(2)])


class CounterStore(Protocol):
    async def increment(self, key: str, window_s: int) -> int:
        """Increment the counter for `key` in the current window and return the new value."""
        ...


class RedisCounterStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def increment(self, key: str, window_s: int) -> int:
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, window_s, nx=True)
            count, _ = await pipe.execute()
        return int(count)


class MemoryCounterStore:
    """Single-process store for tests. Not shared between processes."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    async def increment(self, key: str, window_s: int) -> int:
        self._counts[key] = self._counts.get(key, 0) + 1
        return self._counts[key]


class RateLimiter:
    """Checks named buckets ("auth", "search", ...) for a caller key."""

    def __init__(self, store: CounterStore, limits: dict[str, RateLimit]) -> None:
        self._store = store
        self._limits = limits

    async def hit(self, bucket: str, caller: str) -> None:
        """Count one request; raise `RateLimitedError` when over the limit."""
        limit = self._limits[bucket]
        window = int(time.time()) // limit.window_s
        count = await self._store.increment(f"rl:{bucket}:{caller}:{window}", limit.window_s)
        if count > limit.count:
            raise RateLimitedError()
