"""Care link routes (PRD §8, FR-M2-01..12, FR-BE-20)."""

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
    model_config = ConfigDict(extra="forbid")
    patient_email: EmailStr


class SendLinkResponse(BaseModel):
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
    msg = await service.send_request(actor, patient_email=str(body.patient_email))
    return SendLinkResponse(message=msg)


@router.get("")
async def list_links(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> list[CareLinkResponse]:
    """List all care links where the authenticated user is either patient or member."""
    links = await service.list_links(actor)
    return [CareLinkResponse.from_domain(link) for link in links]


@router.post("/{link_id}/accept")
async def accept_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """Patient accepts a pending care link request, activating data sharing."""
    return CareLinkResponse.from_domain(await service.accept(actor, link_id))


@router.post("/{link_id}/decline")
async def decline_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """Patient declines a pending care link request."""
    return CareLinkResponse.from_domain(await service.decline(actor, link_id))


@router.post("/{link_id}/end")
async def end_or_cancel_link(
    link_id: UUID,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[CareLinkService, Depends(_link_service)],
) -> CareLinkResponse:
    """End an active care link (either party) or cancel a pending request (member)."""
    return CareLinkResponse.from_domain(await service.end_or_cancel(actor, link_id))
