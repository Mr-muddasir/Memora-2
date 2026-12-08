"""Lightweight async circuit breaker for AI component calls (PRD §10.6).

Opens after `failure_threshold` consecutive infrastructure failures and fails
fast with `AiUnavailableError` for `reset_timeout_s` seconds so a degraded AI
backend never stalls request workers. Domain validation errors (such as
`NoSpeechRecognizedError`) do not trip the breaker.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable

from app.domain.errors import AiUnavailableError, DomainError


class CircuitBreaker:
    """Tracks consecutive AI failures and short-circuits calls while open."""

    def __init__(self, *, failure_threshold: int = 5, reset_timeout_s: float = 60.0) -> None:
        self._threshold = max(failure_threshold, 1)
        self._reset_s = max(reset_timeout_s, 1.0)
        self._consecutive_failures = 0
        self._opened_at: float | None = None

    @property
    def is_open(self) -> bool:
        """True while the breaker is tripped and within `reset_timeout_s`."""
        if self._opened_at is None:
            return False
        return (time.monotonic() - self._opened_at) < self._reset_s

    async def call[T](self, fn: Callable[[], Awaitable[T]]) -> T:
        """Execute `fn`, tripping the breaker on unexpected exceptions."""
        if self.is_open:
            raise AiUnavailableError()
        try:
            result = await fn()
        except DomainError:
            # Expected domain outcomes (e.g. NoSpeechRecognizedError) are not outages.
            raise
        except Exception as exc:
            self._record_failure()
            raise AiUnavailableError() from exc
        else:
            self._reset()
            return result

    def _record_failure(self) -> None:
        self._consecutive_failures += 1
        if self._consecutive_failures >= self._threshold:
            self._opened_at = time.monotonic()

    def _reset(self) -> None:
        self._consecutive_failures = 0
        self._opened_at = None
