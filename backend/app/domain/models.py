"""Immutable domain value objects shared across services and repositories."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.enums import LinkStatus, Role


@dataclass(frozen=True, slots=True)
class Actor:
    """The authenticated user making a request."""

    user_id: UUID
    role: Role


@dataclass(frozen=True, slots=True)
class Profile:
    """User profile stored in Postgres `profiles` (PRD §7.1)."""

    user_id: UUID
    name: str
    email: str
    role: Role
    llm_consent_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AuthTokens:
    """Access + refresh token pair returned on login and refresh."""

    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "bearer"  # noqa: S105


@dataclass(frozen=True, slots=True)
class CareLink:
    """Care relationship between a Patient and a Doctor or Caretaker (PRD §7.1)."""

    link_id: UUID
    patient_id: UUID
    member_id: UUID
    requester_role: Role
    status: LinkStatus
    requested_at: datetime
    responded_at: datetime | None
    ended_at: datetime | None
    patient_name: str = ""
    member_name: str = ""


def visibility_summary_for_role(role: Role) -> tuple[str, ...]:
    """Plain-English list of what a Doctor or Caretaker will see once linked (FR-M2-04)."""
    if role is Role.DOCTOR:
        return (
            "Text notes",
            "Photographs and detected items",
            "Health readings and PDF reports",
            "Consultation transcripts and care notes they save for you",
        )
    if role is Role.CARETAKER:
        return (
            "Health readings and PDF reports",
            "Consultation transcripts and care notes",
            "Reminders and follow-ups (they can also create and edit them)",
        )
    return ()
