"""Care link routes (PRD §8, FR-M2-01..12, FR-BE-20).

Care links connect a Patient with a Doctor or Caretaker. A Doctor or Caretaker
initiates a link request by the Patient's email, and the Patient can accept,
decline, or later end the link. Doctors and Caretakers can also cancel pending
requests or end active links they belong to.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr

from app.common.deps import get_current_actor, rate_limit
from app.domain.enums import LinkStatus, Role
from app.domain.models import Actor, CareLink, visibility_summary_for_role
from app.services.care_link import CareLinkService

router = APIRouter(prefix="/links", tags=["links"])


class SendLinkRequest(BaseModel):
    """Payload used by a Doctor or Caretaker to invite a Patient to link."""

    model_config = ConfigDict(extra="forbid")
    patient_email: EmailStr


class SendLinkResponse(BaseModel):
    """Neutral confirmation message returned after a link request is submitted."""

    message: str


class CareLinkResponse(BaseModel):
    """Care link view including participant names and role-based visibility summary."""

    link_id: UUID
    patient_id: UUID
    member_id: UUID
    patient_name: str
    member_name: str
    requester_role: Role
    status: LinkStatus
    requested_at: datetime
    responded_at: datetime | None
    ended_at: datetime | None
    visibility_summary: list[str]

    @classmethod
    def from_domain(cls, link: CareLink) -> CareLinkResponse:
        """Convert a `CareLink` domain model and attach human-readable visibility rules."""
        return cls(
            link_id=link.link_id,
            patient_id=link.patient_id,
            member_id=link.member_id,
            patient_name=link.patient_name,
            member_name=link.member_name,
            requester_role=link.requester_role,
            status=link.status,
            requested_at=link.requested_at,
            responded_at=link.responded_at,
            ended_at=link.ended_at,
            visibility_summary=list(visibility_summary_for_role(link.requester_role)),
        )


def _link_service(request: Request) -> CareLinkService:
    """Pull the shared `CareLinkService` instance from `app.state`."""
    svc: CareLinkService = request.app.state.care_link_service
    return svc


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(rate_limit("default"))],
)
async def send_link_request(
    body: SendLinkRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> SendLinkResponse:
    """Allow a Doctor or Caretaker to request a care link with a Patient by email."""
    # `get_current_actor` ensures a valid JWT; the service checks role & duplicate rules.
    msg = await service.send_request(actor, patient_email=str(body.patient_email))
    # Return HTTP 202 with a neutral message so non-existent patient emails aren't leaked.
    return SendLinkResponse(message=msg)


@router.get("")
async def list_links(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> list[CareLinkResponse]:
    """List all care links where the authenticated user is either patient or member."""
    # Fetch links belonging to the caller and attach each link's role-based visibility summary.
    links = await service.list_links(actor)
    return [CareLinkResponse.from_domain(link) for link in links]


@router.post("/{link_id}/accept")
async def accept_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """Patient accepts a pending care link request, activating data sharing."""
    # Service verifies the caller is the link's Patient and the link is currently pending.
    return CareLinkResponse.from_domain(await service.accept(actor, link_id))


@router.post("/{link_id}/decline")
async def decline_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """Patient declines a pending care link request."""
    # Service verifies the caller is the link's Patient and transitions the link to declined.
    return CareLinkResponse.from_domain(await service.decline(actor, link_id))


@router.post("/{link_id}/end")
async def end_or_cancel_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """End an active care link (either party) or cancel a pending request (member)."""
    # Service enforces who can cancel (member) vs end (either party) and records `ended_at`.
    return CareLinkResponse.from_domain(await service.end_or_cancel(actor, link_id))
