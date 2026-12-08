"""AuthService: registration, verification gate, login, reset, profile, deletion (M1)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.common.clock import Clock
from app.common.logging import get_logger, hash_user_id
from app.domain.enums import Role
from app.domain.errors import AccessDeniedError, Messages, NotFoundError, ValidationFailedError
from app.domain.models import Actor, AuthTokens, Profile
from app.domain.password_policy import validate_password
from app.repositories.auth_provider import AuthProvider
from app.repositories.user import ProfileRepository

_log = get_logger(__name__)


class AccountDeleter(Protocol):
    async def delete_account(self, user_id: UUID, role: Role) -> None: ...


class AuthService:
    """Implements FR-M1-01 through FR-M1-20 and FR-M5-21."""

    def __init__(
        self,
        *,
        auth: AuthProvider,
        profiles: ProfileRepository,
        deleter: AccountDeleter,
        clock: Clock,
        min_password_length: int = 8,
    ) -> None:
        self._auth = auth
        self._profiles = profiles
        self._deleter = deleter
        self._clock = clock
        self._min_password_length = min_password_length

    async def register(
        self,
        *,
        name: str,
        email: str,
        password: str,
        role: Role,
        privacy_notice_accepted: bool,
    ) -> Profile:
        """Create account + immutable profile role and trigger verification email (FR-M1-01..05)."""
        if not privacy_notice_accepted:
            raise ValidationFailedError(
                "You must accept the privacy notice before creating an account."
            )
        clean_name = _validate_name(name)
        validate_password(password, min_length=self._min_password_length)

        identity = await self._auth.register(email=email, password=password)
        now = self._clock.now()
        try:
            await self._profiles.create(
                user_id=identity.user_id, name=clean_name, role=role, created_at=now
            )
        except Exception:
            # Roll back the auth identity so failed profile writes don't leave orphan users.
            await self._auth.delete_user(identity.user_id)
            raise
        _log.info("user_registered", user_hash=hash_user_id(identity.user_id), role=role.value)
        return Profile(
            user_id=identity.user_id,
            name=clean_name,
            email=identity.email,
            role=role,
            llm_consent_at=None,
            created_at=now,
        )

    async def resend_verification(self, *, email: str) -> None:
        """Re-send verification email without revealing whether the address exists (FR-M1-03)."""
        await self._auth.resend_verification(email=email)

    async def login(self, *, email: str, password: str) -> tuple[Profile, AuthTokens]:
        """Log in verified user and return profile + tokens (FR-M1-06..08)."""
        identity, tokens = await self._auth.login(email=email, password=password)
        profile = await self._profiles.get_by_id(identity.user_id, email=identity.email)
        if profile is None:
            raise NotFoundError()
        _log.info(
            "user_logged_in", user_hash=hash_user_id(profile.user_id), role=profile.role.value
        )
        return profile, tokens

    async def refresh(self, *, refresh_token: str) -> AuthTokens:
        return await self._auth.refresh(refresh_token=refresh_token)

    async def logout(self, *, access_token: str, user_id: UUID) -> None:
        await self._auth.logout(access_token=access_token)
        _log.info("user_logged_out", user_hash=hash_user_id(user_id))

    async def request_password_reset(self, *, email: str) -> str:
        """Always returns the same message to prevent account enumeration (FR-M1-13)."""
        await self._auth.request_password_reset(email=email)
        return Messages.PASSWORD_RESET_SENT

    async def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        """Validate password policy before resetting (FR-M1-05, FR-M1-14)."""
        validate_password(new_password, min_length=self._min_password_length)
        await self._auth.confirm_password_reset(token=token, new_password=new_password)

    async def get_profile(self, user_id: UUID) -> Profile:
        email = (await self._auth.get_email(user_id)) or ""
        profile = await self._profiles.get_by_id(user_id, email=email)
        if profile is None:
            raise NotFoundError()
        return profile

    async def update_profile(
        self,
        actor: Actor,
        *,
        name: str | None = None,
        new_email: str | None = None,
    ) -> tuple[Profile, bool]:
        """Update name and/or request email change (FR-M1-15/16). Role is never editable."""
        if name is None and new_email is None:
            raise ValidationFailedError("Provide a new name or email address to update.")
        if name is not None:
            await self._profiles.update_name(actor.user_id, _validate_name(name))
        email_change_pending = False
        if new_email is not None:
            await self._auth.request_email_change(user_id=actor.user_id, new_email=new_email)
            email_change_pending = True
        return await self.get_profile(actor.user_id), email_change_pending

    async def record_llm_consent(self, actor: Actor) -> Profile:
        """Record external LLM service consent for a Patient (FR-M5-21)."""
        if actor.role is not Role.PATIENT:
            raise AccessDeniedError()
        await self._profiles.record_llm_consent(actor.user_id, self._clock.now())
        return await self.get_profile(actor.user_id)

    async def delete_account(self, actor: Actor, *, confirm: bool) -> None:
        """Delete user account and all owned data after explicit confirmation (FR-M1-19/20)."""
        if not confirm:
            raise ValidationFailedError("Account deletion must be confirmed.")
        await self._deleter.delete_account(actor.user_id, actor.role)


def _validate_name(raw: str) -> str:
    clean = " ".join(raw.split())
    if not clean or len(clean) > 100:  # noqa: PLR2004
        raise ValidationFailedError("Name must be between 1 and 100 characters.")
    return clean
