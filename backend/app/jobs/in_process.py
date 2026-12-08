"""Background job scheduler for memory processing and repeatable deletion (FR-BE-08).

In local/dev and single-container setups, jobs run asynchronously in tracked
background tasks with graceful drain on shutdown. When `eager=True` (used in
deterministic tests), jobs run to completion before returning while still
exercising the exact two-step `save Processing -> job -> Ready | Failed` flow.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from uuid import UUID

from app.common.logging import get_logger

_log = get_logger(__name__)

MemoryTaskFn = Callable[[UUID, UUID], Awaitable[None]]


class InProcessMemoryJobScheduler:
    """Schedules `process_memory` and `execute_delete_memory` asynchronously."""

    def __init__(self, *, eager: bool = False) -> None:
        """Initialize the scheduler; `eager=True` runs jobs inline for tests."""
        self._eager = eager
        self._process_fn: MemoryTaskFn | None = None
        self._delete_fn: MemoryTaskFn | None = None
        # Track active `asyncio.Task` objects so shutdown can wait for them cleanly.
        self._pending: set[asyncio.Task[None]] = set()

    def bind(
        self,
        *,
        process_fn: MemoryTaskFn,
        delete_fn: MemoryTaskFn,
    ) -> None:
        """Attach the service's processing and deletion coroutines at startup."""
        self._process_fn = process_fn
        self._delete_fn = delete_fn

    async def schedule_process(self, owner_id: UUID, memory_id: UUID) -> None:
        """Enqueue background transcription/indexing for `(owner_id, memory_id)`."""
        assert self._process_fn is not None  # noqa: S101
        await self._dispatch(self._process_fn, owner_id, memory_id)

    async def schedule_delete(self, owner_id: UUID, memory_id: UUID) -> None:
        """Enqueue idempotent cleanup of a deleted memory's passages, vectors, and files."""
        assert self._delete_fn is not None  # noqa: S101
        await self._dispatch(self._delete_fn, owner_id, memory_id)

    async def _dispatch(self, fn: MemoryTaskFn, owner_id: UUID, memory_id: UUID) -> None:
        """Run the task immediately if `eager`, or spawn a tracked background task."""
        if self._eager:
            await fn(owner_id, memory_id)
            return
        task = asyncio.create_task(self._safe_run(fn, owner_id, memory_id))
        self._pending.add(task)
        # Automatically remove the task from `_pending` once it finishes.
        task.add_done_callback(self._pending.discard)

    @staticmethod
    async def _safe_run(fn: MemoryTaskFn, owner_id: UUID, memory_id: UUID) -> None:
        """Execute a background job and log exceptions instead of crashing the event loop."""
        try:
            await fn(owner_id, memory_id)
        except Exception as exc:  # noqa: BLE001
            _log.exception(
                "background_memory_job_crashed",
                memory_id=str(memory_id),
                error_type=type(exc).__name__,
            )

    async def drain(self) -> None:
        """Wait for all in-flight jobs during graceful shutdown (PRD §14.4)."""
        if self._pending:
            await asyncio.gather(*list(self._pending), return_exceptions=True)
