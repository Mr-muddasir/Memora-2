"""Access-token verification (FR-BE-02, PRD §13).

Two implementations behind one `TokenVerifier` protocol:
- `LocalTokenVerifier`: HS256 tokens issued by the local auth adapter (dev/tests).
- `JwksTokenVerifier`: Supabase tokens, verified against the project's JWKS
  (signature, `exp`, `aud`, `iss`, `role`), with an in-memory key cache.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

import httpx
import jwt
from jwt import PyJWK

from app.common.logging import get_logger
from app.domain.errors import UnauthenticatedError

_log = get_logger(__name__)

LOCAL_ISSUER = "memora-local"
_REQUIRED_CLAIMS = ["exp", "iat", "sub", "aud", "iss"]
_JWKS_ALGORITHMS = ["ES256", "RS256", "EdDSA"]
_LEEWAY_S = 30


@dataclass(frozen=True, slots=True)
class TokenClaims:
    """The verified facts the backend uses from an access token."""

    user_id: UUID
    session_id: str | None


class TokenVerifier(Protocol):
    """Contract for validating a Bearer JWT and extracting `TokenClaims`."""

    async def verify(self, token: str) -> TokenClaims:
        """Return verified claims or raise `UnauthenticatedError`."""
        ...


def _claims_from_payload(payload: dict[str, Any]) -> TokenClaims:
    """Extract and validate `sub` (user UUID) and optional `session_id` from JWT claims."""
    try:
        user_id = UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise UnauthenticatedError() from exc
    session_id = payload.get("session_id")
    return TokenClaims(user_id=user_id, session_id=str(session_id) if session_id else None)


class LocalTokenVerifier:
    """Verifies HS256 tokens signed with `LOCAL_JWT_SECRET`."""

    def __init__(self, secret: str, audience: str) -> None:
        """Store the symmetric HMAC secret and expected JWT audience."""
        self._secret = secret
        self._audience = audience

    async def verify(self, token: str) -> TokenClaims:
        """Decode and validate an HS256 token's signature, expiry, audience, and issuer."""
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                audience=self._audience,
                issuer=LOCAL_ISSUER,
                leeway=_LEEWAY_S,
                options={"require": _REQUIRED_CLAIMS},
            )
        except jwt.PyJWTError as exc:
            raise UnauthenticatedError() from exc
        return _claims_from_payload(payload)


class JwksTokenVerifier:
    """Verifies Supabase access tokens with keys from the JWKS endpoint.

    Keys are cached for `cache_ttl_s`. An unknown `kid` triggers at most one
    refresh per `min_refresh_interval_s`, so forged tokens cannot hammer the
    JWKS endpoint.
    """

    def __init__(
        self,
        *,
        jwks_url: str,
        issuer: str,
        audience: str,
        http: httpx.AsyncClient,
        cache_ttl_s: float = 600,
        min_refresh_interval_s: float = 30,
    ) -> None:
        self._jwks_url = jwks_url
        self._issuer = issuer
        self._audience = audience
        self._http = http
        self._cache_ttl_s = cache_ttl_s
        self._min_refresh_interval_s = min_refresh_interval_s
        self._keys: dict[str, PyJWK] = {}
        self._fetched_at = float("-inf")
        self._attempted_at = float("-inf")
        self._lock = asyncio.Lock()

    async def verify(self, token: str) -> TokenClaims:
        """Verify a Supabase JWT against the cached JWKS public keys and required claims."""
        # Look up the public key matching the token's `kid` header (refreshing cache if needed).
        key = await self._signing_key(token)
        try:
            payload = jwt.decode(
                token,
                key,
                algorithms=_JWKS_ALGORITHMS,
                audience=self._audience,
                issuer=self._issuer,
                leeway=_LEEWAY_S,
                options={"require": _REQUIRED_CLAIMS},
            )
        except jwt.PyJWTError as exc:
            raise UnauthenticatedError() from exc
        # Reject Supabase `anon` or `service_role` tokens; only `authenticated` user JWTs pass.
        if payload.get("role") != "authenticated":
            raise UnauthenticatedError()
        return _claims_from_payload(payload)

    async def _signing_key(self, token: str) -> PyJWK:
        """Read `kid` from the unverified JWT header and return the matching `PyJWK`."""
        try:
            kid = jwt.get_unverified_header(token).get("kid")
        except jwt.PyJWTError as exc:
            raise UnauthenticatedError() from exc
        if not isinstance(kid, str):
            raise UnauthenticatedError()
        # Refresh JWKS if this `kid` is unknown or the cache TTL has elapsed.
        if kid not in self._keys or self._cache_expired():
            await self._refresh(force=kid not in self._keys)
        key = self._keys.get(kid)
        if key is None:
            raise UnauthenticatedError()
        return key

    def _cache_expired(self) -> bool:
        """Return True when the cached JWKS keys are older than `cache_ttl_s`."""
        return time.monotonic() - self._fetched_at > self._cache_ttl_s

    async def _refresh(self, *, force: bool) -> None:
        """Fetch fresh JWKS keys under an async lock, rate-limited by `min_refresh_interval_s`."""
        async with self._lock:
            now = time.monotonic()
            # Throttle refreshes so attackers sending random `kid` values cannot DDoS JWKS.
            if now - self._attempted_at < self._min_refresh_interval_s:
                return
            if not force and now - self._fetched_at <= self._cache_ttl_s:
                return  # another request refreshed while we waited for the lock
            self._attempted_at = now
            try:
                response = await self._http.get(self._jwks_url, timeout=5.0)
                response.raise_for_status()
                keys = response.json().get("keys", [])
                self._keys = {k["kid"]: PyJWK(k) for k in keys if isinstance(k.get("kid"), str)}
                self._fetched_at = time.monotonic()
            except (httpx.HTTPError, ValueError, jwt.PyJWTError) as exc:
                # Keep the old keys; a JWKS outage must not log every user out at once.
                _log.warning("jwks_refresh_failed", error_type=type(exc).__name__)
