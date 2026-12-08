"""FastAPI application factory (PRD §5, §8, §13).

This is the composition root of the backend. `create_app()` builds the FastAPI
instance, connects to Postgres, MongoDB, and Redis during startup (`lifespan`),
wires all adapters, repositories, and services onto `app.state`, installs
security/rate-limit/logging middleware, and mounts all v1 API routers.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.adapters.minilm_pgvector import MiniLmPgvectorSemanticIndex
from app.ai.adapters.whisper_speech import WhisperSpeechRecognizer
from app.ai.circuit_breaker import CircuitBreaker
from app.ai.fakes import FakeSemanticIndex, FakeSpeechRecognizer
from app.ai.interfaces import SemanticIndex, SpeechRecognizer
from app.common.clock import Clock, SystemClock
from app.common.errors import register_error_handlers
from app.common.logging import configure_logging, get_logger
from app.common.middleware import (
    BodySizeLimitMiddleware,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.common.rate_limit import RateLimit, RateLimiter, RedisCounterStore
from app.common.security import JwksTokenVerifier, LocalTokenVerifier, TokenVerifier
from app.config import (
    AuthProviderName,
    EmbedAdapterName,
    Settings,
    SpeechAdapterName,
    StorageAdapterName,
    get_settings,
)
from app.jobs.delete_user import UserDeletionRunner
from app.jobs.in_process import InProcessMemoryJobScheduler
from app.repositories.auth_provider import (
    AuthProvider,
    LocalAuthProvider,
    SupabaseAuthProvider,
)
from app.repositories.care_link import CareLinkRepository, PostgresCareLinkRepository
from app.repositories.db import DataStores, create_data_stores
from app.repositories.files import FileStorage, LocalFileStorage, SupabaseFileStorage
from app.repositories.memory import MemoryRepository, MongoMemoryRepository
from app.repositories.passage import MongoPassageRepository, PassageRepository
from app.repositories.user import PostgresProfileRepository, ProfileRepository
from app.routers.auth import router as auth_router
from app.routers.health import ReadinessChecker
from app.routers.health import router as health_router
from app.routers.links import router as links_router
from app.routers.memories import router as memories_router
from app.routers.profile import router as profile_router
from app.routers.search import router as search_router
from app.services.access import AccessService
from app.services.auth import AuthService
from app.services.care_link import CareLinkService
from app.services.memory import MemoryService
from app.services.search import ItemSightingLookup, SearchService
from app.services.speech import SpeechService

_log = get_logger(__name__)
API_V1_PREFIX = "/api/v1"


def _build_rate_limits(settings: Settings) -> dict[str, RateLimit]:
    """Parse human-readable rate-limit strings (e.g. '60/minute') into `RateLimit` rules."""
    return {
        "default": RateLimit.parse(settings.rate_limit_default),
        "auth": RateLimit.parse(settings.rate_limit_auth),
        "search": RateLimit.parse(settings.rate_limit_search),
        "ask": RateLimit.parse(settings.rate_limit_ask),
    }


def _build_token_verifier(settings: Settings, http: httpx.AsyncClient) -> TokenVerifier:
    """Choose local HS256 JWT verification (dev/test) or Supabase JWKS verification."""
    if settings.auth_provider is AuthProviderName.LOCAL:
        assert settings.local_jwt_secret is not None  # noqa: S101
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


# Adapter factories below let the app swap local/fake implementations (for dev &
# tests) with Supabase, Whisper, and pgvector/MiniLM via environment settings.
def _build_auth_provider(settings: Settings, http: httpx.AsyncClient, clock: Clock) -> AuthProvider:
    """Instantiate either the local in-memory/Postgres auth adapter or Supabase Auth."""
    if settings.auth_provider is AuthProviderName.LOCAL:
        assert settings.local_jwt_secret is not None  # noqa: S101
        return LocalAuthProvider(
            jwt_secret=settings.local_jwt_secret.get_secret_value(),
            audience=settings.jwt_audience,
            access_ttl_s=settings.access_token_ttl_s,
            refresh_ttl_s=settings.refresh_token_ttl_s,
            clock=clock,
        )
    assert settings.supabase_url is not None  # noqa: S101
    assert settings.supabase_service_key is not None  # noqa: S101
    return SupabaseAuthProvider(
        supabase_url=settings.supabase_url,
        service_key=settings.supabase_service_key.get_secret_value(),
        http=http,
    )


def _build_file_storage(settings: Settings, http: httpx.AsyncClient) -> FileStorage:
    """Instantiate either local disk file storage or Supabase Storage buckets."""
    if settings.storage_adapter is StorageAdapterName.LOCAL:
        return LocalFileStorage(settings.local_storage_dir)
    assert settings.supabase_url is not None  # noqa: S101
    assert settings.supabase_service_key is not None  # noqa: S101
    return SupabaseFileStorage(
        supabase_url=settings.supabase_url,
        service_key=settings.supabase_service_key.get_secret_value(),
        buckets=(settings.storage_bucket_photos, settings.storage_bucket_audio),
        http=http,
    )


def _build_speech_recognizer(settings: Settings) -> SpeechRecognizer:
    """Instantiate either the deterministic fake or local Whisper with a circuit breaker."""
    if settings.speech_adapter is SpeechAdapterName.FAKE:
        return FakeSpeechRecognizer()
    return WhisperSpeechRecognizer(
        model_name=settings.speech_model,
        compute_type=settings.speech_compute,
        breaker=CircuitBreaker(
            failure_threshold=settings.ai_circuit_failures,
            reset_timeout_s=float(settings.ai_circuit_reset_s),
        ),
    )


def _build_semantic_index(
    settings: Settings, session_factory: async_sessionmaker[AsyncSession]
) -> SemanticIndex:
    """Instantiate either the fake semantic index or MiniLM + pgvector with a circuit breaker."""
    if settings.embed_adapter is EmbedAdapterName.FAKE:
        return FakeSemanticIndex()
    return MiniLmPgvectorSemanticIndex(
        session_factory=session_factory,
        model_name=settings.embed_model,
        breaker=CircuitBreaker(
            failure_threshold=settings.ai_circuit_failures,
            reset_timeout_s=float(settings.ai_circuit_reset_s),
        ),
    )


def create_app(
    *,
    settings: Settings | None = None,
    stores: DataStores | None = None,
    readiness_checker: ReadinessChecker | None = None,
    token_verifier: TokenVerifier | None = None,
    rate_limiter: RateLimiter | None = None,
    auth_provider: AuthProvider | None = None,
    profiles: ProfileRepository | None = None,
    care_links: CareLinkRepository | None = None,
    memories: MemoryRepository | None = None,
    passages: PassageRepository | None = None,
    semantic_index: SemanticIndex | None = None,
    speech_recognizer: SpeechRecognizer | None = None,
    item_lookup: ItemSightingLookup | None = None,
    file_storage: FileStorage | None = None,
    eager_jobs: bool = False,
    clock: Clock | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level, cfg.log_hash_salt.get_secret_value())
    parsed_limits = _build_rate_limits(cfg)
    active_clock = clock or SystemClock()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Manage startup (DB pools, HTTP client, service wiring) and graceful shutdown."""
        http_client = httpx.AsyncClient()
        owned_stores = create_data_stores(cfg) if stores is None else None
        active_stores = stores or owned_stores
        assert active_stores is not None  # noqa: S101

        # Wire repositories, AI adapters, and services onto `app.state`.
        scheduler = _wire_app_state(
            app,
            cfg=cfg,
            stores=active_stores,
            http_client=http_client,
            parsed_limits=parsed_limits,
            clock=active_clock,
            readiness_checker=readiness_checker,
            token_verifier=token_verifier,
            rate_limiter=rate_limiter,
            auth_provider=auth_provider,
            profiles=profiles,
            care_links=care_links,
            memories=memories,
            passages=passages,
            semantic_index=semantic_index,
            speech_recognizer=speech_recognizer,
            item_lookup=item_lookup,
            file_storage=file_storage,
            eager_jobs=eager_jobs,
        )
        _log.info("app_started", env=cfg.app_env.value)
        try:
            yield
        finally:
            # Drain in-flight background jobs before closing HTTP/DB connections.
            await scheduler.drain()
            await http_client.aclose()
            if owned_stores is not None:
                await owned_stores.close()
            _log.info("app_stopped")

    # Disable interactive Swagger/OpenAPI docs in production for security.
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
    _install_middleware_and_routers(app, cfg)
    return app


def _wire_app_state(
    app: FastAPI,
    *,
    cfg: Settings,
    stores: DataStores,
    http_client: httpx.AsyncClient,
    parsed_limits: dict[str, RateLimit],
    clock: Clock,
    readiness_checker: ReadinessChecker | None,
    token_verifier: TokenVerifier | None,
    rate_limiter: RateLimiter | None,
    auth_provider: AuthProvider | None,
    profiles: ProfileRepository | None,
    care_links: CareLinkRepository | None,
    memories: MemoryRepository | None,
    passages: PassageRepository | None,
    semantic_index: SemanticIndex | None,
    speech_recognizer: SpeechRecognizer | None,
    item_lookup: ItemSightingLookup | None,
    file_storage: FileStorage | None,
    eager_jobs: bool,
) -> InProcessMemoryJobScheduler:
    """Build all repositories, AI adapters, and domain services and attach them to `app.state`."""
    # Step 1: Construct low-level adapters (auth, Postgres, MongoDB, pgvector, Whisper, files).
    active_auth = auth_provider or _build_auth_provider(cfg, http_client, clock)
    active_profiles = profiles or PostgresProfileRepository(stores.pg_session_factory)
    active_links = care_links or PostgresCareLinkRepository(stores.pg_session_factory)
    active_memories = memories or MongoMemoryRepository(stores.mongo_db["memories"])
    active_passages = passages or MongoPassageRepository(stores.mongo_db["text_passages"])
    active_index = semantic_index or _build_semantic_index(cfg, stores.pg_session_factory)
    active_speech = speech_recognizer or _build_speech_recognizer(cfg)
    active_files = file_storage or _build_file_storage(cfg, http_client)

    # Step 2: Build AccessService, background job scheduler, and MemoryService (with circular bind).
    access_service = AccessService(active_links)
    scheduler = InProcessMemoryJobScheduler(eager=eager_jobs)
    memory_service = MemoryService(
        memories=active_memories,
        passages=active_passages,
        semantic_index=active_index,
        speech_recognizer=active_speech,
        files=active_files,
        profiles=active_profiles,
        access=access_service,
        scheduler=scheduler,
        clock=clock,
        audio_bucket=cfg.storage_bucket_audio,
        max_voice_seconds=cfg.max_voice_seconds,
        max_transcript_chars=cfg.max_transcript_chars,
        max_transcript_file_bytes=cfg.max_transcript_file_mb * 1024 * 1024,
        default_page_size=cfg.page_size,
        passage_words=cfg.passage_words,
        passage_overlap=cfg.passage_overlap,
    )
    scheduler.bind(
        process_fn=memory_service.process_memory,
        delete_fn=memory_service.execute_delete_memory,
    )
    # Step 3: Build the UserDeletionRunner that cascades account deletion across all stores.
    deleter = UserDeletionRunner(
        auth=active_auth,
        profiles=active_profiles,
        links=active_links,
        clock=clock,
        cleanup_hooks=(memory_service.cleanup_owner_data,),
    )

    # Step 4: Expose services and helpers on `app.state` for FastAPI route dependencies.
    app.state.settings = cfg
    app.state.stores = stores
    app.state.readiness_checker = readiness_checker or stores
    app.state.token_verifier = token_verifier or _build_token_verifier(cfg, http_client)
    app.state.rate_limiter = rate_limiter or RateLimiter(
        RedisCounterStore(stores.redis), parsed_limits
    )
    app.state.profiles = active_profiles
    app.state.care_links = active_links
    app.state.access_service = access_service
    app.state.memory_service = memory_service
    app.state.speech_recognizer = active_speech
    app.state.semantic_index = active_index
    app.state.speech_service = SpeechService(
        recognizer=active_speech, max_query_seconds=cfg.max_voice_query_seconds
    )
    app.state.search_service = SearchService(
        semantic_index=active_index,
        memories=active_memories,
        passages=active_passages,
        profiles=active_profiles,
        item_lookup=item_lookup,
        top_k=cfg.search_top_k,
        min_relevance=cfg.min_relevance,
    )
    app.state.job_scheduler = scheduler
    app.state.auth_service = AuthService(
        auth=active_auth,
        profiles=active_profiles,
        deleter=deleter,
        clock=clock,
        min_password_length=cfg.min_password_length,
    )
    app.state.care_link_service = CareLinkService(
        links=active_links,
        profiles=active_profiles,
        auth=active_auth,
        clock=clock,
        max_pending_requests=cfg.max_pending_link_requests,
    )
    return scheduler


def _install_middleware_and_routers(app: FastAPI, cfg: Settings) -> None:
    """Register global error handlers, security/logging middleware, and v1 API routers."""
    register_error_handlers(app)
    if cfg.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        )
    # Middleware wraps in reverse order of `add_middleware` calls: RequestContext runs outermost.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=cfg.max_request_mb * 1024 * 1024)
    app.add_middleware(SecurityHeadersMiddleware, hsts=cfg.is_production)
    app.add_middleware(RequestContextMiddleware)

    # Mount health probes both under `/api/v1` and at root (`/health`, `/ready`).
    app.include_router(health_router, prefix=API_V1_PREFIX)
    app.include_router(health_router)
    app.include_router(auth_router, prefix=API_V1_PREFIX)
    app.include_router(profile_router, prefix=API_V1_PREFIX)
    app.include_router(links_router, prefix=API_V1_PREFIX)
    app.include_router(memories_router, prefix=API_V1_PREFIX)
    app.include_router(search_router, prefix=API_V1_PREFIX)
