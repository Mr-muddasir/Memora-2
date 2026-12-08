"""CareLinkService: send, list, accept, decline, cancel and end care links (M2).

Manages the full lifecycle of a CareLink between a Patient and a care-team
member (Doctor or Caretaker). State transitions (`pending` -> `active` /
`declined` / `cancelled`, `active` -> `ended`) are validated by the domain
state machine in `app.domain.care_link_state`.
"""

from __future__ import annotations

from uuid import UUID, uuid4

from app.common.clock import Clock
from app.common.logging import get_logger, hash_user_id
from app.domain.care_link_state import (
    LinkEvent,
    LinkParty,
    next_status,
    resolve_end_event,
)
from app.domain.enums import LinkStatus, Role
from app.domain.errors import (
    AccessDeniedError,
    ConflictError,
    Messages,
    NotFoundError,
    RateLimitedError,
)
from app.domain.models import Actor, CareLink
from app.repositories.auth_provider import AuthProvider
from app.repositories.care_link import CareLinkRepository
from app.repositories.user import ProfileRepository

_log = get_logger(__name__)


class CareLinkService:
    """Implements FR-M2-01 through FR-M2-12."""

    def __init__(
        self,
        *,
        links: CareLinkRepository,
        profiles: ProfileRepository,
        auth: AuthProvider,
        clock: Clock,
        max_pending_requests: int = 20,
    ) -> None:
        """Wire repositories, auth lookup, clock, and pending-request cap."""
        self._links = links
        self._profiles = profiles
        self._auth = auth
        self._clock = clock
        self._max_pending = max_pending_requests

    async def send_request(self, actor: Actor, *, patient_email: str) -> str:
        """Doctor or Caretaker sends a care link request by patient email (FR-M2-01..03).

        Returns the exact same confirmation message whether or not the email
        belongs to a Patient account (FR-M2-02, NFR-SEC-15).
        """
        # Only Doctors and Caretakers ("members") can initiate a care link request.
        if not actor.role.is_member:
            raise AccessDeniedError()

        # Cap how many unanswered requests one member can have open at once (spam guard).
        pending_count = await self._links.count_pending_by_member(actor.user_id)
        if pending_count >= self._max_pending:
            raise RateLimitedError("You have reached the maximum number of pending link requests.")

        # Look up the target email; return the neutral message if missing or self-targeted.
        target_id = await self._auth.find_user_id_by_email(patient_email)
        if target_id is None or target_id == actor.user_id:
            return Messages.LINK_REQUEST_SENT

        # Only Patient accounts can receive care link requests; still return neutral text if not.
        target_profile = await self._profiles.get_by_id(target_id)
        if target_profile is None or target_profile.role is not Role.PATIENT:
            return Messages.LINK_REQUEST_SENT

        # Prevent duplicate pending or active links between the same Patient and member.
        if await self._links.has_open_link(target_id, actor.user_id):
            raise ConflictError(Messages.LINK_ALREADY_EXISTS)

        # Create the link in `pending` state awaiting the Patient's response.
        link = CareLink(
            link_id=uuid4(),
            patient_id=target_id,
            member_id=actor.user_id,
            requester_role=actor.role,
            status=LinkStatus.PENDING,
            requested_at=self._clock.now(),
            responded_at=None,
            ended_at=None,
        )
        await self._links.create(link)
        _log.info(
            "care_link_requested",
            actor_hash=hash_user_id(actor.user_id),
            role=actor.role.value,
        )
        return Messages.LINK_REQUEST_SENT

    async def list_links(self, actor: Actor) -> list[CareLink]:
        """List all links where the actor is either patient or member (FR-M2-04/09)."""
        return await self._links.list_for_user(actor.user_id)

    async def accept(self, actor: Actor, link_id: UUID) -> CareLink:
        """Patient accepts a pending request -> Active (FR-M2-05)."""
        return await self._transition(actor, link_id, LinkEvent.ACCEPT)

    async def decline(self, actor: Actor, link_id: UUID) -> CareLink:
        """Patient declines a pending request -> Declined (FR-M2-05)."""
        return await self._transition(actor, link_id, LinkEvent.DECLINE)

    async def end_or_cancel(self, actor: Actor, link_id: UUID) -> CareLink:
        """End an active link (either party) or cancel a pending request (member) (FR-M2-06/07)."""
        link = await self._load_for_party(actor, link_id)
        # Map status (`pending` -> CANCEL, `active` -> END); domain rules check who may act.
        event = resolve_end_event(link.status)
        return await self._apply(actor, link, event)

    async def _transition(self, actor: Actor, link_id: UUID, event: LinkEvent) -> CareLink:
        """Load a link visible to `actor` and apply a state-machine event."""
        link = await self._load_for_party(actor, link_id)
        return await self._apply(actor, link, event)

    async def _load_for_party(self, actor: Actor, link_id: UUID) -> CareLink:
        """Fetch a link and return 404 if it doesn't exist or `actor` is not a participant."""
        link = await self._links.get_by_id(link_id)
        if link is None or actor.user_id not in {link.patient_id, link.member_id}:
            # Hide existence of other users' links (PRD §6).
            raise NotFoundError()
        return link

    async def _apply(self, actor: Actor, link: CareLink, event: LinkEvent) -> CareLink:
        """Validate the transition in the domain state machine and persist the new status."""
        # Identify whether the caller is the Patient or the Doctor/Caretaker on this link.
        party = LinkParty.PATIENT if actor.user_id == link.patient_id else LinkParty.MEMBER
        new_status = next_status(link.status, event, party)
        now = self._clock.now()
        # Stamp `responded_at` on accept/decline, and `ended_at` when an active link ends.
        responded_at = now if event in {LinkEvent.ACCEPT, LinkEvent.DECLINE} else None
        ended_at = now if new_status is LinkStatus.ENDED else None

        await self._links.update_status(
            link.link_id,
            new_status,
            responded_at=responded_at,
            ended_at=ended_at,
        )
        _log.info(
            "care_link_transitioned",
            actor_hash=hash_user_id(actor.user_id),
            link_event=event.value,
            new_status=new_status.value,
        )
        # Re-read the persisted link so participant names and timestamps are returned fresh.
        updated = await self._links.get_by_id(link.link_id)
        assert updated is not None  # noqa: S101
        return updated
