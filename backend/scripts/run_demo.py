"""Local demo server with pre-verified dummy accounts and synthetic sample data.

Runs the real FastAPI app backed by in-memory repositories and fake AI adapters
so you can log in and explore the Flutter app without Docker, Postgres, MongoDB,
or Redis. Never use this in production.

Usage:
    cd backend
    uv run python scripts/run_demo.py
"""

from __future__ import annotations

import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Ensure `backend/` is on sys.path when invoked as `python scripts/run_demo.py`.
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.common.clock import SystemClock  # noqa: E402
from app.config import AppEnv, AuthProviderName, Settings  # noqa: E402
from app.domain.enums import Action, LinkStatus, MemoryType, Role  # noqa: E402
from app.domain.models import Actor, CareLink  # noqa: E402
from app.services.search import ItemSighting  # noqa: E402
from tests.fakes import build_in_memory_app  # noqa: E402

DEMO_PASSWORD = "MemoraDemo!2026"

DEMO_ACCOUNTS: tuple[tuple[str, str, str, Role], ...] = (
    ("Anna Smith", "anna@example.com", DEMO_PASSWORD, Role.PATIENT),
    ("Dr. Lee", "doctor@example.com", DEMO_PASSWORD, Role.DOCTOR),
    ("Carl Caretaker", "caretaker@example.com", DEMO_PASSWORD, Role.CARETAKER),
)


def _demo_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env=AppEnv.LOCAL,
        log_level="INFO",
        log_hash_salt="demo-local-only-salt-at-least-32-characters",
        cors_origins=[],
        auth_provider=AuthProviderName.LOCAL,
        local_jwt_secret="demo-local-only-jwt-secret-at-least-32-chars",
        database_url="postgresql+asyncpg://memora:memora@localhost:5432/memora",
        mongodb_uri="mongodb://localhost:27017",
        redis_url="redis://localhost:6379/0",
    )


async def _seed_demo_data(app: FastAPI) -> None:
    auth_service = app.state.auth_service
    auth_provider = app.state.auth_service._auth
    links_repo = app.state.care_links
    memory_service = app.state.memory_service
    item_lookup = app.state.test_item_lookup
    now = datetime.now(UTC)

    created_ids: dict[Role, UUID] = {}
    for name, email, password, role in DEMO_ACCOUNTS:
        profile = await auth_service.register(
            name=name,
            email=email,
            password=password,
            role=role,
            privacy_notice_accepted=True,
        )
        token = auth_provider.latest_verification_token(profile.user_id)
        if token is not None:
            await auth_provider.verify_email_token(token)
        created_ids[role] = profile.user_id

    patient_id = created_ids[Role.PATIENT]
    doctor_id = created_ids[Role.DOCTOR]
    caretaker_id = created_ids[Role.CARETAKER]

    # Active links between Anna and both Dr. Lee and Carl Caretaker
    for member_id, m_role in ((doctor_id, Role.DOCTOR), (caretaker_id, Role.CARETAKER)):
        await links_repo.create(
            CareLink(
                link_id=uuid4(),
                patient_id=patient_id,
                member_id=member_id,
                requester_role=m_role,
                status=LinkStatus.ACTIVE,
                requested_at=now - timedelta(days=2),
                responded_at=now - timedelta(days=1),
                ended_at=None,
            )
        )

    patient_actor = Actor(patient_id, Role.PATIENT)
    doctor_actor = Actor(doctor_id, Role.DOCTOR)

    await memory_service.create_text_note(
        patient_actor,
        text="My spare house keys are in the blue bowl by the front door.",
    )
    await memory_service.create_transcript(
        patient_actor,
        patient_id=None,
        text=(
            "Dr. Lee recommended walking 20 minutes after lunch and taking blood pressure "
            "readings every morning before breakfast."
        ),
    )
    await memory_service.create_care_note(
        doctor_actor,
        patient_id=patient_id,
        text="Please bring your blood pressure log to next Tuesday's check-up.",
    )

    await app.state.access_service.require(
        doctor_actor, patient_id, MemoryType.TEXT_NOTE.data_type, Action.VIEW
    )

    item_lookup.add(
        patient_id,
        ItemSighting(
            item_id=uuid4(),
            memory_id=uuid4(),
            item_name="keys",
            item_key="key",
            place_label="kitchen shelf",
            sighted_at=now - timedelta(hours=3),
            origin="detected",
            confidence=0.94,
        ),
    )


def create_demo_app() -> FastAPI:
    app, _, _, _ = build_in_memory_app(_demo_settings(), clock=SystemClock())
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
    )
    base_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def demo_lifespan(target: FastAPI) -> AsyncIterator[None]:
        async with base_lifespan(target):
            await _seed_demo_data(target)
            yield

    app.router.lifespan_context = demo_lifespan
    return app


def main() -> None:
    print("\n=== Memora Local Demo Server ===")
    print("URL: http://127.0.0.1:8000  (Android emulator: http://10.0.2.2:8000)")
    print("API docs: http://127.0.0.1:8000/docs")
    print("\nDummy accounts (all pre-verified):")
    for name, email, password, role in DEMO_ACCOUNTS:
        print(f"  - {role.value:<9} | {email:<22} | {password} ({name})")
    print()

    app = create_demo_app()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
