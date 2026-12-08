"""Profile, LLM consent, and account deletion routes (PRD §8, FR-M1-15..20, FR-M5-21)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.common.deps import get_current_actor
from app.domain.models import Actor
from app.routers.auth import ProfileResponse
from app.services.auth import AuthService

router = APIRouter(tags=["profile"])


class UpdateProfileRequest(BaseModel):
    """Role is intentionally excluded; `extra='forbid'` rejects any role-change attempt."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None


class UpdateProfileResponse(BaseModel):
    profile: ProfileResponse
    email_change_pending: bool


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: bool


def _auth_service(request: Request) -> AuthService:
    svc: AuthService = request.app.state.auth_service
    return svc


@router.get("/profile")
async def get_profile(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> ProfileResponse:
    """Return the authenticated user's profile."""
    profile = await service.get_profile(actor.user_id)
    return ProfileResponse.from_domain(profile)


@router.patch("/profile")
async def update_profile(
    body: UpdateProfileRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> UpdateProfileResponse:
    """Update display name and/or initiate a verified email change."""
    profile, pending = await service.update_profile(
        actor,
        name=body.name,
        new_email=str(body.email) if body.email is not None else None,
    )
    return UpdateProfileResponse(
        profile=ProfileResponse.from_domain(profile),
        email_change_pending=pending,
    )


@router.post("/profile/llm-consent")
async def record_llm_consent(
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> ProfileResponse:
    """Record the Patient's explicit consent to use cloud LLM Q&A features."""
    profile = await service.record_llm_consent(actor)
    return ProfileResponse.from_domain(profile)


@router.delete("/account", status_code=status.HTTP_202_ACCEPTED)
async def delete_account(
    body: DeleteAccountRequest,
    actor: Annotated[Actor, Depends(get_current_actor)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> dict[str, str]:
    """Permanently delete the caller's account and owned data (requires `confirm=true`)."""
    await service.delete_account(actor, confirm=body.confirm)
    return {"status": "deleted"}
