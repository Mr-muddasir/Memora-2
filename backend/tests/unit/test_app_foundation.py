"""Integration-style tests for the FastAPI foundation (middleware, errors, health, auth deps)."""

from __future__ import annotations

import time
from typing import Annotated
from uuid import uuid4

import httpx
import jwt
import pytest
from asgi_lifespan import LifespanManager
from fastapi import Depends, FastAPI
from pydantic import BaseModel

from app.common.deps import get_token_claims, rate_limit
from app.common.rate_limit import MemoryCounterStore, RateLimit, RateLimiter
from app.common.security import LOCAL_ISSUER, LocalTokenVerifier, TokenClaims
from app.config import Settings
from app.domain.errors import AccessDeniedError
from app.main import create_app


class _FakeReadiness:
    def __init__(self, healthy: bool = True) -> None:
        self.healthy = healthy

    async def check_readiness(self) -> dict[str, bool]:
        return {"postgres": self.healthy, "mongodb": True, "redis": True}


class _SampleBody(BaseModel):
    count: int


def _build_test_app(
    settings: Settings, *, healthy: bool = True, max_request_mb: int | None = None
) -> FastAPI:
    if max_request_mb is not None:
        settings = settings.model_copy(update={"max_request_mb": max_request_mb})
    assert settings.local_jwt_secret is not None
    verifier = LocalTokenVerifier(
        settings.local_jwt_secret.get_secret_value(), settings.jwt_audience
    )
    limiter = RateLimiter(
        MemoryCounterStore(),
        {
            "default": RateLimit.parse("100/minute"),
            "auth": RateLimit.parse("2/minute"),
            "search": RateLimit.parse("10/minute"),
            "ask": RateLimit.parse("10/minute"),
        },
    )
    app = create_app(
        settings=settings,
        readiness_checker=_FakeReadiness(healthy),
        token_verifier=verifier,
        rate_limiter=limiter,
    )

    @app.get("/_test/protected")
    async def protected(
        claims: Annotated[TokenClaims, Depends(get_token_claims)],
    ) -> dict[str, str]:
        return {"user_id": str(claims.user_id)}

    @app.get("/_test/limited", dependencies=[Depends(rate_limit("auth"))])
    async def limited() -> dict[str, str]:
        return {"ok": "yes"}

    @app.get("/_test/denied")
    async def denied() -> None:
        raise AccessDeniedError()

    @app.get("/_test/crash")
    async def crash() -> None:
        raise RuntimeError("sensitive internal detail")

    @app.post("/_test/validate")
    async def validate(body: _SampleBody) -> dict[str, int]:
        return {"count": body.count}

    return app


@pytest.mark.asyncio
async def test_health_and_ready_and_security_headers(test_settings: Settings) -> None:
    app = _build_test_app(test_settings, healthy=True)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        res = await client.get("/api/v1/health", headers={"X-Request-ID": "req-12345678"})
        assert res.status_code == 200
        assert res.json() == {"status": "ok"}
        assert res.headers["x-request-id"] == "req-12345678"
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"
        assert res.headers["cache-control"] == "no-store"

        ready = await client.get("/api/v1/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "ready"


@pytest.mark.asyncio
async def test_ready_returns_503_when_store_unhealthy(test_settings: Settings) -> None:
    app = _build_test_app(test_settings, healthy=False)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        res = await client.get("/api/v1/ready")
        assert res.status_code == 503
        assert res.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


@pytest.mark.asyncio
async def test_error_envelope_for_domain_validation_404_and_500(test_settings: Settings) -> None:
    app = _build_test_app(test_settings)
    async with (
        LifespanManager(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        ) as client,
    ):
        denied = await client.get("/_test/denied")
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "ACCESS_DENIED"
        assert denied.json()["error"]["message"] == "You do not have access to this information."
        assert denied.json()["error"]["request_id"]

        not_found = await client.get("/api/v1/does-not-exist")
        assert not_found.status_code == 404
        assert not_found.json()["error"]["code"] == "NOT_FOUND"

        bad = await client.post("/_test/validate", json={"count": "not-an-int"})
        assert bad.status_code == 422
        assert bad.json()["error"]["code"] == "VALIDATION_ERROR"
        assert bad.json()["error"]["details"][0]["field"] == "count"

        crash = await client.get("/_test/crash")
        assert crash.status_code == 500
        assert crash.json()["error"]["code"] == "INTERNAL"
        assert "sensitive internal detail" not in crash.text


@pytest.mark.asyncio
async def test_bearer_auth_and_rate_limit_and_body_size_cap(test_settings: Settings) -> None:
    app = _build_test_app(test_settings, max_request_mb=1)
    assert test_settings.local_jwt_secret is not None
    uid = uuid4()
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(uid),
            "aud": test_settings.jwt_audience,
            "iss": LOCAL_ISSUER,
            "iat": now,
            "exp": now + 300,
        },
        test_settings.local_jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    async with (
        LifespanManager(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        no_auth = await client.get("/_test/protected")
        assert no_auth.status_code == 401
        assert no_auth.json()["error"]["code"] == "UNAUTHENTICATED"

        ok = await client.get("/_test/protected", headers={"Authorization": f"Bearer {token}"})
        assert ok.status_code == 200
        assert ok.json() == {"user_id": str(uid)}

        # Rate limit bucket "auth" is 2/minute
        assert (await client.get("/_test/limited")).status_code == 200
        assert (await client.get("/_test/limited")).status_code == 200
        limited = await client.get("/_test/limited")
        assert limited.status_code == 429
        assert limited.json()["error"]["code"] == "RATE_LIMITED"

        # Body > 1 MB rejected with 413
        huge = b"x" * (1024 * 1024 + 10)
        too_big = await client.post(
            "/_test/validate", content=huge, headers={"Content-Type": "application/json"}
        )
        assert too_big.status_code == 413
        assert too_big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
