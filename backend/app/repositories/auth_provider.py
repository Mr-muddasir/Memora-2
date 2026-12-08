"""AuthProvider protocol plus Local (Argon2 + HS256) and Supabase adapters (ADR-001).

Production uses `SupabaseAuthProvider` (Supabase owns passwords and emails).
Development and automated tests use `LocalAuthProvider` (Argon2id password
hashing + HS256 JWTs) so the entire test suite runs offline without internet.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID, uuid4

import httpx
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.common.clock import Clock
from app.common.security import LOCAL_ISSUER
from app.domain.errors import (
    ConflictError,
    EmailNotVerifiedError,
    Messages,
    UnauthenticatedError,
    ValidationFailedError,
)
from app.domain.models import AuthTokens

_hasher = PasswordHasher()


@dataclass(frozen=True, slots=True)
class AuthIdentity:
    """Minimal identity record returned by the AuthProvider."""

    user_id: UUID
    email: str
    email_verified: bool


class AuthProvider(Protocol):
    """Port abstracting identity provider operations (Local dev/test vs Supabase)."""

    async def register(self, *, email: str, password: str) -> AuthIdentity: ...

    async def resend_verification(self, *, email: str) -> None: ...

    async def login(self, *, email: str, password: str) -> tuple[AuthIdentity, AuthTokens]: ...

    async def refresh(self, *, refresh_token: str) -> AuthTokens: ...

    async def logout(self, *, access_token: str) -> None: ...

    async def request_password_reset(self, *, email: str) -> None: ...

    async def confirm_password_reset(self, *, token: str, new_password: str) -> None: ...

    async def request_email_change(self, *, user_id: UUID, new_email: str) -> None: ...

    async def get_email(self, user_id: UUID) -> str | None: ...

    async def find_user_id_by_email(self, email: str) -> UUID | None: ...

    async def delete_user(self, user_id: UUID) -> None: ...


@dataclass(slots=True)
class _LocalUser:
    user_id: UUID
    email: str
    password_hash: str
    email_verified: bool = False
    pending_email: str | None = None


class LocalAuthProvider:
    """In-memory / local dev auth adapter using Argon2id + HS256 JWTs (ADR-001).

    Supports verification and reset token flows cleanly for dev and testing.
    """

    def __init__(
        self,
        *,
        jwt_secret: str,
        audience: str,
        access_ttl_s: int,
        refresh_ttl_s: int,
        clock: Clock,
    ) -> None:
        self._secret = jwt_secret
        self._audience = audience
        self._access_ttl_s = access_ttl_s
        self._refresh_ttl_s = refresh_ttl_s
        self._clock = clock
        self._by_id: dict[UUID, _LocalUser] = {}
        self._by_email: dict[str, UUID] = {}
        self._verify_tokens: dict[str, UUID] = {}
        self._reset_tokens: dict[str, UUID] = {}
        self._email_change_tokens: dict[str, UUID] = {}
        self._refresh_tokens: dict[str, UUID] = {}

    @staticmethod
    def _norm(email: str) -> str:
        return email.strip().lower()

    async def register(self, *, email: str, password: str) -> AuthIdentity:
        """Hash password with Argon2id, store unverified user, and issue verification token."""
        norm = self._norm(email)
        if norm in self._by_email:
            raise ConflictError(Messages.EMAIL_ALREADY_REGISTERED)
        uid = uuid4()
        user = _LocalUser(
            user_id=uid,
            email=norm,
            password_hash=_hasher.hash(password),
            email_verified=False,
        )
        self._by_id[uid] = user
        self._by_email[norm] = uid
        self._verify_tokens[secrets.token_urlsafe(32)] = uid
        return AuthIdentity(user_id=uid, email=norm, email_verified=False)

    async def resend_verification(self, *, email: str) -> None:
        uid = self._by_email.get(self._norm(email))
        if uid is not None and not self._by_id[uid].email_verified:
            self._verify_tokens[secrets.token_urlsafe(32)] = uid

    def latest_verification_token(self, user_id: UUID) -> str | None:
        """Dev/test helper to retrieve the issued email verification token."""
        for token, uid in reversed(list(self._verify_tokens.items())):
            if uid == user_id:
                return token
        return None

    def latest_reset_token(self, user_id: UUID) -> str | None:
        """Dev/test helper to retrieve the issued password reset token."""
        for token, uid in reversed(list(self._reset_tokens.items())):
            if uid == user_id:
                return token
        return None

    def latest_email_change_token(self, user_id: UUID) -> str | None:
        """Dev/test helper to retrieve the issued email-change verification token."""
        for token, uid in reversed(list(self._email_change_tokens.items())):
            if uid == user_id:
                return token
        return None

    async def verify_email_token(self, token: str) -> None:
        uid = self._verify_tokens.pop(token, None)
        if uid is None or uid not in self._by_id:
            raise ValidationFailedError("Verification link is invalid or expired.")
        self._by_id[uid].email_verified = True

    async def verify_email_change_token(self, token: str) -> None:
        uid = self._email_change_tokens.pop(token, None)
        if uid is None or uid not in self._by_id:
            raise ValidationFailedError("Email verification link is invalid or expired.")
        user = self._by_id[uid]
        if user.pending_email is None:
            raise ValidationFailedError("No pending email change.")
        if user.pending_email in self._by_email:
            raise ConflictError(Messages.EMAIL_ALREADY_REGISTERED)
        self._by_email.pop(user.email, None)
        user.email = user.pending_email
        user.pending_email = None
        self._by_email[user.email] = uid

    async def login(self, *, email: str, password: str) -> tuple[AuthIdentity, AuthTokens]:
        """Verify Argon2id password hash, enforce email verification, and mint JWT pair."""
        uid = self._by_email.get(self._norm(email))
        if uid is None:
            raise UnauthenticatedError(Messages.INVALID_CREDENTIALS)
        user = self._by_id[uid]
        try:
            _hasher.verify(user.password_hash, password)
        except VerifyMismatchError as exc:
            raise UnauthenticatedError(Messages.INVALID_CREDENTIALS) from exc
        if not user.email_verified:
            raise EmailNotVerifiedError()
        tokens = self._issue_tokens(uid)
        return AuthIdentity(user_id=uid, email=user.email, email_verified=True), tokens

    async def refresh(self, *, refresh_token: str) -> AuthTokens:
        """Consume a single-use refresh token and issue a rotated access/refresh pair."""
        uid = self._refresh_tokens.pop(refresh_token, None)
        if uid is None or uid not in self._by_id:
            raise UnauthenticatedError()
        return self._issue_tokens(uid)

    async def logout(self, *, access_token: str) -> None:
        # Stateless JWTs expire; revoke any refresh tokens belonging to the user.
        try:
            payload = jwt.decode(
                access_token,
                self._secret,
                algorithms=["HS256"],
                audience=self._audience,
                issuer=LOCAL_ISSUER,
            )
            uid = UUID(str(payload["sub"]))
        except (jwt.PyJWTError, ValueError, KeyError):
            return
        for tok, owner in list(self._refresh_tokens.items()):
            if owner == uid:
                self._refresh_tokens.pop(tok, None)

    async def request_password_reset(self, *, email: str) -> None:
        uid = self._by_email.get(self._norm(email))
        if uid is not None:
            self._reset_tokens[secrets.token_urlsafe(32)] = uid

    async def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        uid = self._reset_tokens.pop(token, None)
        if uid is None or uid not in self._by_id:
            raise ValidationFailedError("Password reset link is invalid or expired.")
        self._by_id[uid].password_hash = _hasher.hash(new_password)
        # Revoke existing refresh tokens after password reset.
        for tok, owner in list(self._refresh_tokens.items()):
            if owner == uid:
                self._refresh_tokens.pop(tok, None)

    async def request_email_change(self, *, user_id: UUID, new_email: str) -> None:
        norm = self._norm(new_email)
        if norm in self._by_email:
            raise ConflictError(Messages.EMAIL_ALREADY_REGISTERED)
        user = self._by_id.get(user_id)
        if user is None:
            raise UnauthenticatedError()
        # Old email remains active until the new address is verified (FR-M1-16, PRD §2).
        user.pending_email = norm
        self._email_change_tokens[secrets.token_urlsafe(32)] = user_id

    async def get_email(self, user_id: UUID) -> str | None:
        user = self._by_id.get(user_id)
        return user.email if user is not None else None

    async def find_user_id_by_email(self, email: str) -> UUID | None:
        return self._by_email.get(self._norm(email))

    async def delete_user(self, user_id: UUID) -> None:
        user = self._by_id.pop(user_id, None)
        if user is not None:
            self._by_email.pop(user.email, None)
        for store in (
            self._verify_tokens,
            self._reset_tokens,
            self._email_change_tokens,
            self._refresh_tokens,
        ):
            for tok, owner in list(store.items()):
                if owner == user_id:
                    store.pop(tok, None)

    def _issue_tokens(self, user_id: UUID) -> AuthTokens:
        """Sign an HS256 access JWT and record a new opaque refresh token."""
        now = self._clock.now()
        exp = now + timedelta(seconds=self._access_ttl_s)
        access = jwt.encode(
            {
                "sub": str(user_id),
                "aud": self._audience,
                "iss": LOCAL_ISSUER,
                "iat": int(now.timestamp()),
                "exp": int(exp.timestamp()),
                "session_id": secrets.token_hex(8),
            },
            self._secret,
            algorithm="HS256",
        )
        refresh = secrets.token_urlsafe(32)
        self._refresh_tokens[refresh] = user_id
        return AuthTokens(
            access_token=access,
            refresh_token=refresh,
            expires_in=self._access_ttl_s,
        )


class SupabaseAuthProvider:
    """Production adapter calling Supabase GoTrue REST API (FR-BE-04)."""

    def __init__(self, *, supabase_url: str, service_key: str, http: httpx.AsyncClient) -> None:
        self._base = f"{supabase_url.rstrip('/')}/auth/v1"
        self._headers = {
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
        }
        self._http = http

    async def register(self, *, email: str, password: str) -> AuthIdentity:
        """Call Supabase `/auth/v1/signup` to create the user and send verification email."""
        res = await self._http.post(
            f"{self._base}/signup",
            headers=self._headers,
            json={"email": email.strip().lower(), "password": password},
            timeout=10.0,
        )
        if res.status_code == 422:  # noqa: PLR2004
            raise ConflictError(Messages.EMAIL_ALREADY_REGISTERED)
        res.raise_for_status()
        data = res.json()
        user = data.get("user") or data
        return AuthIdentity(
            user_id=UUID(user["id"]),
            email=str(user["email"]),
            email_verified=user.get("email_confirmed_at") is not None,
        )

    async def resend_verification(self, *, email: str) -> None:
        await self._http.post(
            f"{self._base}/resend",
            headers=self._headers,
            json={"type": "signup", "email": email.strip().lower()},
            timeout=10.0,
        )

    async def login(self, *, email: str, password: str) -> tuple[AuthIdentity, AuthTokens]:
        """Exchange email/password for Supabase JWTs; map unconfirmed emails to 403."""
        res = await self._http.post(
            f"{self._base}/token?grant_type=password",
            headers=self._headers,
            json={"email": email.strip().lower(), "password": password},
            timeout=10.0,
        )
        if res.status_code == 400:  # noqa: PLR2004
            body = res.json()
            if "not confirmed" in str(body.get("error_description", "")).lower():
                raise EmailNotVerifiedError()
            raise UnauthenticatedError(Messages.INVALID_CREDENTIALS)
        res.raise_for_status()
        data = res.json()
        user = data["user"]
        return (
            AuthIdentity(
                user_id=UUID(user["id"]),
                email=str(user["email"]),
                email_verified=True,
            ),
            AuthTokens(
                access_token=str(data["access_token"]),
                refresh_token=str(data["refresh_token"]),
                expires_in=int(data.get("expires_in", 3600)),
            ),
        )

    async def refresh(self, *, refresh_token: str) -> AuthTokens:
        res = await self._http.post(
            f"{self._base}/token?grant_type=refresh_token",
            headers=self._headers,
            json={"refresh_token": refresh_token},
            timeout=10.0,
        )
        if res.status_code >= 400:  # noqa: PLR2004
            raise UnauthenticatedError()
        data = res.json()
        return AuthTokens(
            access_token=str(data["access_token"]),
            refresh_token=str(data["refresh_token"]),
            expires_in=int(data.get("expires_in", 3600)),
        )

    async def logout(self, *, access_token: str) -> None:
        await self._http.post(
            f"{self._base}/logout",
            headers={**self._headers, "Authorization": f"Bearer {access_token}"},
            timeout=10.0,
        )

    async def request_password_reset(self, *, email: str) -> None:
        await self._http.post(
            f"{self._base}/recover",
            headers=self._headers,
            json={"email": email.strip().lower()},
            timeout=10.0,
        )

    async def confirm_password_reset(self, *, token: str, new_password: str) -> None:
        res = await self._http.put(
            f"{self._base}/user",
            headers={**self._headers, "Authorization": f"Bearer {token}"},
            json={"password": new_password},
            timeout=10.0,
        )
        if res.status_code >= 400:  # noqa: PLR2004
            raise ValidationFailedError("Password reset link is invalid or expired.")

    async def request_email_change(self, *, user_id: UUID, new_email: str) -> None:
        res = await self._http.put(
            f"{self._base}/admin/users/{user_id}",
            headers=self._headers,
            json={"email": new_email.strip().lower(), "email_confirm": False},
            timeout=10.0,
        )
        if res.status_code >= 400:  # noqa: PLR2004
            raise ConflictError(Messages.EMAIL_ALREADY_REGISTERED)

    async def get_email(self, user_id: UUID) -> str | None:
        res = await self._http.get(
            f"{self._base}/admin/users/{user_id}", headers=self._headers, timeout=10.0
        )
        if res.status_code != 200:  # noqa: PLR2004
            return None
        email = res.json().get("email")
        return str(email) if email else None

    async def find_user_id_by_email(self, email: str) -> UUID | None:
        res = await self._http.get(
            f"{self._base}/admin/users",
            headers=self._headers,
            params={"filter": email.strip().lower()},
            timeout=10.0,
        )
        if res.status_code != 200:  # noqa: PLR2004
            return None
        target = email.strip().lower()
        for user in res.json().get("users", []):
            if str(user.get("email", "")).lower() == target:
                return UUID(user["id"])
        return None

    async def delete_user(self, user_id: UUID) -> None:
        await self._http.delete(
            f"{self._base}/admin/users/{user_id}", headers=self._headers, timeout=10.0
        )
