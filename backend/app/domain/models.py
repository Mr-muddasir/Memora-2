"""Small immutable domain value objects shared across services."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import Role


@dataclass(frozen=True, slots=True)
class Actor:
    """The authenticated user making a request."""

    user_id: UUID
    role: Role
