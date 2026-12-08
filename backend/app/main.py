"""FastAPI application factory (PRD §5, §8, §13)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.common.errors import register_error_handlers
from app.common.logging import configure_logging, get_logger
from app.common.middleware import (
    BodySizeLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.common.rate_limit import RateLimit, RateLimiter, RedisCounterStore
from app.common.security import JwksTokenVerifier, LocalTokenVerifier, TokenVerifier
from app.config import AuthProviderName, Settings, get_settings
from app.repositories.db import DataStores, create_data_stores
from app.routers.health import ReadinessChecker
from app.routers.health import router as health_router

_log = get_logger(__name__)
API_V1_PREFIX = "/api/v1"


def _build_rate_limits(settings: Settings) -> dict[str, RateLimit]:
    return {
        "default": RateLimit.parse(settings.rate_limit_default),
        "auth": RateLimit.parse(settings.rate_limit_auth),
        "search": RateLimit.parse(settings.rate_limit_search),
        "ask": RateLimit.parse(settings.rate_limit_ask),
    }


def _build_token_verifier(settings: Settings, http: httpx.AsyncClient) -> TokenVerifier:
    if settings.auth_provider is AuthProviderName.LOCAL:
        assert settings.local_jwt_secret is not None  # noqa: S101  # checked in Settings
        return LocalTokenVerifier(
            secret=settings.local_jwt_secret.get_secret_value(),
            audience=settings.jwt_audience,
        )
    assert settings.supabase_url is not None  # noqa: S101
    assert settings.supabase_jwks_url is not None  # noqa: S101
    issuer = f"{settings.supabase_url.rstrip('/')}/auth/v1"
    return JwksTokenVerifier(
        jwks_url=settings.supabase_jwks_url,
        issuer=issuer,
        audience=settings.jwt_audience,
        http=http,
    )


def create_app(
    *,
    settings: Settings | None = None,
    stores: DataStores | None = None,
    readiness_checker: ReadinessChecker | None = None,
    token_verifier: TokenVerifier | None = None,
    rate_limiter: RateLimiter | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Optional overrides let tests supply in-memory or fake dependencies without
    monkeypatching module globals.
    """
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_hash_salt.get_secret_value())
    parsed_limits = _build_rate_limits(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        http_client = httpx.AsyncClient()
        owned_stores = create_data_stores(cfg) if stores is None else None
        active_stores = stores or owned_stores
        assert active_stores is not None  # noqa: S101

        app.state.settings = cfg
        app.state.stores = active_stores
        app.state.readiness_checker = readiness_checker or active_stores
        app.state.token_verifier = token_verifier or _build_token_verifier(cfg, http_client)
        app.state.rate_limiter = rate_limiter or RateLimiter(
            RedisCounterStore(active_stores.redis), parsed_limits
        )
        _log.info("app_started", env=cfg.app_env.value)
        try:
            yield
        finally:
            await http_client.aclose()
            if owned_stores is not None:
                await owned_stores.close()
            _log.info("app_stopped")

    docs_url = None if cfg.is_production else "/docs"
    openapi_url = None if cfg.is_production else "/openapi.json"

    app = FastAPI(
        title="Memora API",
        version="0.1.0",
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    register_error_handlers(app)

    # Starlette executes middleware in reverse add order (last added runs outermost).
    if cfg.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=cfg.max_request_mb * 1024 * 1024)
    app.add_middleware(SecurityHeadersMiddleware, hsts=cfg.is_production)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(health_router, prefix=API_V1_PREFIX)
    # Also expose /health and /ready at root for container healthchecks.
    app.include_router(health_router)
    return app
