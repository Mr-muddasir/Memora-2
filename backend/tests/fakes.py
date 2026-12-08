"""Reusable in-memory repositories and app builder for fast unit & API tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

from fastapi import FastAPI

from app.common.clock import FixedClock
from app.common.rate_limit import MemoryCounterStore, RateLimit, RateLimiter
from app.common.security import LocalTokenVerifier
from app.config import Settings
from app.domain.care_link_state import OPEN_STATUSES
from app.domain.enums import LinkStatus, Role
from app.domain.errors import ConflictError, Messages
from app.domain.models import CareLink, Profile
from app.main import create_app
from app.repositories.auth_provider import LocalAuthProvider


class InMemoryProfileRepository:
    def __init__(self) -> None:
        self._items: dict[UUID, Profile] = {}

    async def create(self, *, user_id: UUID, name: str, role: Role, created_at: datetime) -> None:
        self._items[user_id] = Profile(
            user_id=user_id,
            name=name,
            email="",
            role=role,
            llm_consent_at=None,
            created_at=created_at,
        )

    async def get_by_id(self, user_id: UUID, *, email: str = "") -> Profile | None:
        item = self._items.get(user_id)
        if item is None:
            return None
        return replace(item, email=email) if email else item

    async def update_name(self, user_id: UUID, name: str) -> None:
        item = self._items[user_id]
        self._items[user_id] = replace(item, name=name)

    async def record_llm_consent(self, user_id: UUID, consented_at: datetime) -> None:
        item = self._items[user_id]
        self._items[user_id] = replace(item, llm_consent_at=consented_at)

    async def delete(self, user_id: UUID) -> None:
        self._items.pop(user_id, None)


class InMemoryCareLinkRepository:
    def __init__(self, profiles: InMemoryProfileRepository) -> None:
        self._profiles = profiles
        self._items: dict[UUID, CareLink] = {}

    async def has_active_link(self, patient_id: UUID, member_id: UUID) -> bool:
        return any(
            link.patient_id == patient_id
            and link.member_id == member_id
            and link.status is LinkStatus.ACTIVE
            for link in self._items.values()
        )

    async def has_open_link(self, patient_id: UUID, member_id: UUID) -> bool:
        return any(
            link.patient_id == patient_id
            and link.member_id == member_id
            and link.status in OPEN_STATUSES
            for link in self._items.values()
        )

    async def count_pending_by_member(self, member_id: UUID) -> int:
        return sum(
            1
            for link in self._items.values()
            if link.member_id == member_id and link.status is LinkStatus.PENDING
        )

    async def create(self, link: CareLink) -> None:
        if await self.has_open_link(link.patient_id, link.member_id):
            raise ConflictError(Messages.LINK_ALREADY_EXISTS)
        self._items[link.link_id] = link

    def _hydrate(self, link: CareLink) -> CareLink:
        p = self._profiles._items.get(link.patient_id)
        m = self._profiles._items.get(link.member_id)
        return replace(
            link,
            patient_name=p.name if p else "",
            member_name=m.name if m else "",
        )

    async def get_by_id(self, link_id: UUID) -> CareLink | None:
        link = self._items.get(link_id)
        return self._hydrate(link) if link else None

    async def list_for_user(self, user_id: UUID) -> list[CareLink]:
        matching = [
            self._hydrate(link)
            for link in self._items.values()
            if user_id in {link.patient_id, link.member_id}
        ]
        return sorted(matching, key=lambda item: item.requested_at, reverse=True)

    async def update_status(
        self,
        link_id: UUID,
        status: LinkStatus,
        *,
        responded_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> None:
        link = self._items[link_id]
        self._items[link_id] = replace(
            link,
            status=status,
            responded_at=responded_at or link.responded_at,
            ended_at=ended_at or link.ended_at,
        )

    async def end_all_for_user(self, user_id: UUID, ended_at: datetime) -> int:
        count = 0
        for link_id, link in list(self._items.items()):
            if user_id in {link.patient_id, link.member_id} and link.status in OPEN_STATUSES:
                self._items[link_id] = replace(link, status=LinkStatus.ENDED, ended_at=ended_at)
                count += 1
        return count


class _HealthyReadiness:
    async def check_readiness(self) -> dict[str, bool]:
        return {"postgres": True, "mongodb": True, "redis": True}


def build_in_memory_app(
    settings: Settings,
    *,
    max_pending_requests: int = 20,
) -> tuple[FastAPI, LocalAuthProvider, InMemoryProfileRepository, InMemoryCareLinkRepository]:
    """Assemble the real FastAPI app backed by in-memory repos for fast API tests."""
    cfg = settings.model_copy(update={"max_pending_link_requests": max_pending_requests})
    assert cfg.local_jwt_secret is not None
    secret = cfg.local_jwt_secret.get_secret_value()
    clock = FixedClock(datetime.now(UTC))
    auth_provider = LocalAuthProvider(
        jwt_secret=secret,
        audience=cfg.jwt_audience,
        access_ttl_s=cfg.access_token_ttl_s,
        refresh_ttl_s=cfg.refresh_token_ttl_s,
        clock=clock,
    )
    profiles = InMemoryProfileRepository()
    links = InMemoryCareLinkRepository(profiles)
    limiter = RateLimiter(
        MemoryCounterStore(),
        {
            "default": RateLimit.parse("1000/minute"),
            "auth": RateLimit.parse("1000/minute"),
            "search": RateLimit.parse("1000/minute"),
            "ask": RateLimit.parse("1000/minute"),
        },
    )
    app = create_app(
        settings=cfg,
        readiness_checker=_HealthyReadiness(),
        token_verifier=LocalTokenVerifier(secret, cfg.jwt_audience),
        rate_limiter=limiter,
        auth_provider=auth_provider,
        profiles=profiles,
        care_links=links,
        clock=clock,
    )
    return app, auth_provider, profiles, links
