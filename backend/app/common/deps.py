"""Shared FastAPI dependencies: bearer token verification, actor loading, rate limiting."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.common.rate_limit import RateLimiter
from app.common.security import TokenClaims, TokenVerifier
from app.domain.errors import UnauthenticatedError
from app.domain.models import Actor

_bearer = HTTPBearer(auto_error=False)
_BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


async def get_bearer_token(credentials: _BearerCredentials) -> str:
    """Extract raw Bearer token or raise 401."""
    # `auto_error=False` lets us raise our own `UnauthenticatedError` for uniform JSON errors.
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthenticatedError()
    return credentials.credentials


async def get_token_claims(
    request: Request,
    token: Annotated[str, Depends(get_bearer_token)],
) -> TokenClaims:
    """Verify the Bearer JWT on every protected route (FR-BE-02)."""
    # Uses whichever verifier (Local HS256 or Supabase JWKS) was wired at startup.
    verifier: TokenVerifier = request.app.state.token_verifier
    return await verifier.verify(token)


async def get_current_actor(
    request: Request,
    claims: Annotated[TokenClaims, Depends(get_token_claims)],
) -> Actor:
    """Load the verified user's immutable role from Postgres `profiles` (FR-BE-03)."""
    # Role is never trusted from the JWT; we always read it fresh from Postgres `profiles`.
    profiles = request.app.state.profiles
    profile = await profiles.get_by_id(claims.user_id)
    if profile is None:
        raise UnauthenticatedError()
    return Actor(user_id=profile.user_id, role=profile.role)


def rate_limit(bucket: str) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory that enforces a named rate-limit bucket per client IP."""

    async def _check(request: Request) -> None:
        # Increment the Redis counter for `(bucket, client_ip)` and raise 429 if exceeded.
        limiter: RateLimiter = request.app.state.rate_limiter
        client_ip = request.client.host if request.client else "unknown"
        await limiter.hit(bucket, client_ip)

    return _check
