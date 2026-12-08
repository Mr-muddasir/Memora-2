"""Authentication routes (PRD §8, FR-M1-01..14)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.common.deps import get_bearer_token, get_current_actor, rate_limit
from app.domain.enums import Role
from app.domain.models import Actor, AuthTokens, Profile
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

_AuthRateLimit = Depends(rate_limit("auth"))


class RegisterRequest(BaseModel):
    """Payload for creating a new user account."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Role
    privacy_notice_accepted: bool


class ResendVerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(min_length=1, max_length=512)


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=1, max_length=128)


class ProfileResponse(BaseModel):
    """Public profile representation returned by auth and profile endpoints."""

    user_id: UUID
    name: str
    email: str
    role: Role
    llm_consent_at: datetime | None
    created_at: datetime

    @classmethod
    def from_domain(cls, p: Profile) -> ProfileResponse:
        return cls(
            user_id=p.user_id,
            name=p.name,
            email=p.email,
            role=p.role,
            llm_consent_at=p.llm_consent_at,
            created_at=p.created_at,
        )


class TokensResponse(BaseModel):
    """Access and refresh JWT pair returned after login or token refresh."""

    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str

    @classmethod
    def from_domain(cls, t: AuthTokens) -> TokensResponse:
        return cls(
            access_token=t.access_token,
            refresh_token=t.refresh_token,
            expires_in=t.expires_in,
            token_type=t.token_type,
        )


class LoginResponse(BaseModel):
    profile: ProfileResponse
    tokens: TokensResponse


class MessageResponse(BaseModel):
    message: str


def _auth_service(request: Request) -> AuthService:
    svc: AuthService = request.app.state.auth_service
    return svc


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[_AuthRateLimit],
)
async def register(
    body: RegisterRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> ProfileResponse:
    """Register a new Patient, Doctor, or Caretaker and trigger email verification."""
    profile = await service.register(
        name=body.name,
        email=str(body.email),
        password=body.password,
        role=body.role,
        privacy_notice_accepted=body.privacy_notice_accepted,
    )
    return ProfileResponse.from_domain(profile)


@router.post("/resend-verification", dependencies=[_AuthRateLimit])
async def resend_verification(
    body: ResendVerificationRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Resend verification email without revealing whether the address exists."""
    await service.resend_verification(email=str(body.email))
    return MessageResponse(
        message="If this email address is waiting for verification, a new email was sent."
    )


@router.post("/login", dependencies=[_AuthRateLimit])
async def login(
    body: LoginRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> LoginResponse:
    """Authenticate with email/password and return profile plus JWT pair."""
    profile, tokens = await service.login(email=str(body.email), password=body.password)
    return LoginResponse(
        profile=ProfileResponse.from_domain(profile),
        tokens=TokensResponse.from_domain(tokens),
    )


@router.post("/refresh", dependencies=[_AuthRateLimit])
async def refresh(
    body: RefreshRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> TokensResponse:
    """Exchange a valid refresh token for a fresh access/refresh token pair."""
    tokens = await service.refresh(refresh_token=body.refresh_token)
    return TokensResponse.from_domain(tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    actor: Annotated[Actor, Depends(get_current_actor)],
    token: Annotated[str, Depends(get_bearer_token)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> None:
    """Revoke the caller's active session for the presented access token."""
    await service.logout(access_token=token, user_id=actor.user_id)


@router.post("/password-reset", dependencies=[_AuthRateLimit])
async def password_reset(
    body: PasswordResetRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Initiate a password reset email while keeping account existence private."""
    msg = await service.request_password_reset(email=str(body.email))
    return MessageResponse(message=msg)


@router.post("/password-reset/confirm", dependencies=[_AuthRateLimit])
async def password_reset_confirm(
    body: PasswordResetConfirmRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Complete a password reset using the emailed token and a policy-compliant password."""
    await service.confirm_password_reset(token=body.token, new_password=body.new_password)
    return MessageResponse(message="Your password has been updated. You can now log in.")
