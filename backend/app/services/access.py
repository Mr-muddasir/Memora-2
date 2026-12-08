"""AccessService: the single gate for every read or write of patient data (PRD §6).

Services call `require()` (create / list) or `require_record()` (one record)
before touching patient data. The link state is read fresh on every call (no
cache) so that ending a link takes effect with the very next request (FR-M2-08).
"""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.access_policy import can, requires_authorship
from app.domain.enums import Action, DataType, Relationship, Role
from app.domain.errors import AccessDeniedError, NotFoundError
from app.domain.models import Actor


class ActiveLinkReader(Protocol):
    """Port implemented by the care link repository."""

    async def has_active_link(self, patient_id: UUID, member_id: UUID) -> bool:
        """True when an Active link exists between the patient and the member."""
        ...


class AccessService:
    """Decides whether an actor may perform an action on a patient's data."""

    def __init__(self, links: ActiveLinkReader) -> None:
        """Store the repository/reader used to check live care-link status."""
        self._links = links

    async def relationship(self, actor: Actor, patient_id: UUID) -> Relationship:
        """Work out how `actor` relates to `patient_id`."""
        # A Patient only owns their own data; they never have access to another Patient.
        if actor.role is Role.PATIENT:
            if actor.user_id == patient_id:
                return Relationship.OWNER
            return Relationship.NO_ACTIVE_LINK
        # Doctors and Caretakers must have an Active CareLink with this Patient right now.
        if await self._links.has_active_link(patient_id, actor.user_id):
            return Relationship.ACTIVE_LINK
        return Relationship.NO_ACTIVE_LINK

    async def require(
        self, actor: Actor, patient_id: UUID, data_type: DataType, action: Action
    ) -> Relationship:
        """Check a create or list action. Raises `AccessDeniedError` (HTTP 403).

        The actor counts as author: a new record will be theirs, and list
        endpoints narrow results with `author_filter()` where the grant is
        limited to own records.
        """
        # Determine relationship fresh from Postgres, then consult the domain policy matrix.
        relationship = await self.relationship(actor, patient_id)
        if not can(actor.role, relationship, data_type, action, is_author=True):
            raise AccessDeniedError()
        return relationship

    async def require_record(
        self,
        actor: Actor,
        patient_id: UUID,
        data_type: DataType,
        action: Action,
        *,
        author_id: UUID,
    ) -> Relationship:
        """Check an action on one existing record. Raises `NotFoundError` (HTTP 404).

        "Not yours" is reported exactly like "missing" so record ids cannot be probed.
        """
        # Compute relationship and whether the caller originally authored this record.
        relationship = await self.relationship(actor, patient_id)
        is_author = author_id == actor.user_id
        # Deny with 404 NotFound (not 403) so outsiders cannot probe whether a record ID exists.
        if not can(actor.role, relationship, data_type, action, is_author=is_author):
            raise NotFoundError()
        return relationship

    @staticmethod
    def author_filter(actor: Actor, data_type: DataType, action: Action) -> UUID | None:
        """Return the author id a list query must filter by, or None for no filter."""
        # If the role's grant is restricted to "own records", return their user_id to filter by.
        if requires_authorship(actor.role, data_type, action):
            return actor.user_id
        return None
