"""Cursor pagination (PRD §8): `?limit=20&cursor=...` -> `{items, next_cursor}`.

A cursor encodes the sort key of the last returned row: (timestamp, id).
Lists are ordered newest first with the id as a tie-breaker, which keeps paging
stable when several rows share a timestamp and uses the (owner, time) indexes.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.domain.errors import ValidationFailedError

_INVALID_CURSOR = "The page cursor is not valid."
_MAX_CURSOR_LENGTH = 200


@dataclass(frozen=True, slots=True)
class Cursor:
    """Position after which the next page starts."""

    at: datetime
    id: UUID

    def encode(self) -> str:
        raw = json.dumps({"t": self.at.isoformat(), "i": str(self.id)}, separators=(",", ":"))
        return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

    @classmethod
    def decode(cls, value: str) -> Cursor:
        """Parse a client cursor strictly. Raises `ValidationFailedError` when malformed."""
        if len(value) > _MAX_CURSOR_LENGTH:
            raise ValidationFailedError(_INVALID_CURSOR)
        try:
            padded = value + "=" * (-len(value) % 4)
            data = json.loads(base64.urlsafe_b64decode(padded.encode()))
            at = datetime.fromisoformat(data["t"])
            item_id = UUID(data["i"])
        except (binascii.Error, ValueError, KeyError, TypeError) as exc:
            raise ValidationFailedError(_INVALID_CURSOR) from exc
        if at.tzinfo is None:
            raise ValidationFailedError(_INVALID_CURSOR)
        return cls(at=at, id=item_id)


class Page[T](BaseModel):
    """API response shape for every paginated list."""

    items: list[T]
    next_cursor: str | None
