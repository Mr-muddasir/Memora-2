"""Shared FastAPI dependencies: bearer token verification and rate limiting."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.common.rate_limit import RateLimiter
from app.common.security import TokenClaims, TokenVerifier
from app.domain.errors import UnauthenticatedError

_bearer = HTTPBearer(auto_error=False)
_BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


async def get_token_claims(
    request: Request,
    credentials: _BearerCredentials,
) -> TokenClaims:
    """Verify the Bearer JWT on every protected route (FR-BE-02)."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthenticatedError()
    verifier: TokenVerifier = request.app.state.token_verifier
    return await verifier.verify(credentials.credentials)


def rate_limit(bucket: str) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory that enforces a named rate-limit bucket per client IP."""

    async def _check(request: Request) -> None:
        limiter: RateLimiter = request.app.state.rate_limiter
        client_ip = request.client.host if request.client else "unknown"
        await limiter.hit(bucket, client_ip)

    return _check
