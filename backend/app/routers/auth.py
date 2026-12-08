"""Authentication routes (PRD §8, FR-M1-01..14).

This module exposes the HTTP endpoints for account registration, email
verification resends, login, JWT refresh, logout, and password resets.
Each route delegates business rules to `AuthService` and translates domain
objects into strict Pydantic response models.
"""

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
    """Payload for creating a new user account.

    Uses `extra='forbid'` so unexpected JSON fields are rejected with 422.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Role
    privacy_notice_accepted: bool


class ResendVerificationRequest(BaseModel):
    """Payload for requesting another verification email for an unverified account."""

    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class LoginRequest(BaseModel):
    """Email and password credentials submitted at login."""

    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    """Refresh token submitted to obtain a new access/refresh token pair."""

    model_config = ConfigDict(extra="forbid")
    refresh_token: str = Field(min_length=1, max_length=512)


class PasswordResetRequest(BaseModel):
    """Email address for which a password-reset link should be sent."""

    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    """Reset token from email paired with the user's chosen new password."""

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
        """Convert an internal `Profile` domain object into an API response."""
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
        """Convert an internal `AuthTokens` object into an API token payload."""
        return cls(
            access_token=t.access_token,
            refresh_token=t.refresh_token,
            expires_in=t.expires_in,
            token_type=t.token_type,
        )


class LoginResponse(BaseModel):
    """Combined response containing the user's profile and initial JWT pair."""

    profile: ProfileResponse
    tokens: TokensResponse


class MessageResponse(BaseModel):
    """Simple human-readable status message returned by non-data endpoints."""

    message: str


def _auth_service(request: Request) -> AuthService:
    """Pull the shared `AuthService` instance wired onto `app.state` at startup."""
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
    # Validate inputs, enforce password & privacy-notice rules, and create the account.
    profile = await service.register(
        name=body.name,
        email=str(body.email),
        password=body.password,
        role=body.role,
        privacy_notice_accepted=body.privacy_notice_accepted,
    )
    # Return the newly created profile (HTTP 201) without issuing tokens until verified.
    return ProfileResponse.from_domain(profile)


@router.post("/resend-verification", dependencies=[_AuthRateLimit])
async def resend_verification(
    body: ResendVerificationRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Resend verification email without revealing whether the address exists."""
    # Ask the auth provider to resend verification if the account is still unverified.
    await service.resend_verification(email=str(body.email))
    # Always return the same neutral message to prevent email enumeration.
    return MessageResponse(
        message="If this email address is waiting for verification, a new email was sent."
    )


@router.post("/login", dependencies=[_AuthRateLimit])
async def login(
    body: LoginRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> LoginResponse:
    """Authenticate with email/password and return profile plus JWT pair."""
    # Verify credentials, check email verification status, and mint access/refresh JWTs.
    profile, tokens = await service.login(email=str(body.email), password=body.password)
    # Bundle both the user's profile and token pair into the login response.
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
    # Validate the refresh token against the auth provider and rotate the session tokens.
    tokens = await service.refresh(refresh_token=body.refresh_token)
    return TokensResponse.from_domain(tokens)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    actor: Annotated[Actor, Depends(get_current_actor)],
    token: Annotated[str, Depends(get_bearer_token)],
    service: Annotated[AuthService, Depends(_auth_service)],
) -> None:
    """Revoke the caller's active session for the presented access token."""
    # `get_current_actor` already verified the JWT; revoke the session and return 204.
    await service.logout(access_token=token, user_id=actor.user_id)


@router.post("/password-reset", dependencies=[_AuthRateLimit])
async def password_reset(
    body: PasswordResetRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Initiate a password reset email while keeping account existence private."""
    # Trigger a reset email if the user exists; the service returns a neutral message either way.
    msg = await service.request_password_reset(email=str(body.email))
    return MessageResponse(message=msg)


@router.post("/password-reset/confirm", dependencies=[_AuthRateLimit])
async def password_reset_confirm(
    body: PasswordResetConfirmRequest,
    service: Annotated[AuthService, Depends(_auth_service)],
) -> MessageResponse:
    """Complete a password reset using the emailed token and a policy-compliant password."""
    # Validate the new password against the password policy and apply the reset token.
    await service.confirm_password_reset(token=body.token, new_password=body.new_password)
    return MessageResponse(message="Your password has been updated. You can now log in.")
