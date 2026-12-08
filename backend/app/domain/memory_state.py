"""Memory processing status state machine (SRDS Fig 5.28, PRD §5.4, FR-M3-17/18).

Allowed transitions:
    processing --succeed--> ready
    processing --fail--> failed
    failed --retry--> processing
    ready | failed | processing --reprocess (after edit)--> processing
"""

from __future__ import annotations

from app.domain.enums import MemoryStatus
from app.domain.errors import InvalidTransitionError


def can_retry(status: MemoryStatus) -> bool:
    """Only a Failed memory may be manually retried (FR-M3-18)."""
    return status is MemoryStatus.FAILED


def require_retryable(status: MemoryStatus) -> MemoryStatus:
    """Return `PROCESSING` if `status` is `FAILED`, otherwise raise 409."""
    if not can_retry(status):
        raise InvalidTransitionError("Only a failed memory can be retried.")
    return MemoryStatus.PROCESSING
