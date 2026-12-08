"""Reusable in-memory repositories and app builder for fast unit & API tests."""

from __future__ import annotations

import tempfile
from collections.abc import Collection, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI

from app.ai.fakes import FakeSemanticIndex, FakeSpeechRecognizer
from app.common.clock import Clock, FixedClock
from app.common.pagination import Cursor
from app.common.rate_limit import MemoryCounterStore, RateLimit, RateLimiter
from app.common.security import LocalTokenVerifier
from app.config import Settings
from app.domain.care_link_state import OPEN_STATUSES
from app.domain.enums import LinkStatus, MemoryStatus, Role
from app.domain.errors import ConflictError, Messages
from app.domain.models import CareLink, Memory, Profile, TextPassage
from app.main import create_app
from app.repositories.auth_provider import LocalAuthProvider
from app.repositories.files import LocalFileStorage
from app.repositories.memory import MemoryListQuery
from app.services.search import ItemSighting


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

    async def get_names_by_ids(self, user_ids: Collection[UUID]) -> dict[UUID, str]:
        return {uid: self._items[uid].name for uid in user_ids if uid in self._items}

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


class InMemoryMemoryRepository:
    def __init__(self) -> None:
        self._items: dict[UUID, Memory] = {}

    async def create(self, memory: Memory) -> None:
        self._items[memory.memory_id] = memory

    async def get(self, owner_id: UUID, memory_id: UUID) -> Memory | None:
        m = self._items.get(memory_id)
        if m is None or m.owner_id != owner_id:
            return None
        return m

    async def get_many(self, owner_id: UUID, memory_ids: Collection[UUID]) -> dict[UUID, Memory]:
        result: dict[UUID, Memory] = {}
        for mid in memory_ids:
            m = await self.get(owner_id, mid)
            if m is not None:
                result[mid] = m
        return result

    async def find_by_id_unscoped_owner(self, memory_id: UUID) -> UUID | None:
        m = self._items.get(memory_id)
        return m.owner_id if m is not None else None

    async def list_for_owner(
        self, owner_id: UUID, query: MemoryListQuery
    ) -> tuple[list[Memory], Cursor | None]:
        effective = (
            (frozenset({query.memory_type}) & query.allowed_types)
            if query.memory_type is not None
            else query.allowed_types
        )
        matched: list[Memory] = []
        for m in self._items.values():
            if m.owner_id != owner_id or m.memory_type not in effective:
                continue
            if (
                query.consultation_author_id is not None
                and m.memory_type.is_consultation_record
                and m.author_id != query.consultation_author_id
            ):
                continue
            if query.date_from is not None and m.created_at < query.date_from:
                continue
            if query.date_to is not None and m.created_at > query.date_to:
                continue
            if query.item_name and query.item_name.strip().lower() not in m.search_text.lower():
                continue
            if query.cursor is not None:
                c = query.cursor
                if (m.created_at, str(m.memory_id)) >= (c.at, str(c.id)):
                    continue
            matched.append(m)

        matched.sort(key=lambda m: (m.created_at, str(m.memory_id)), reverse=True)
        page = matched[: query.limit]
        next_cursor = (
            Cursor(at=page[-1].created_at, id=page[-1].memory_id)
            if len(matched) > query.limit and page
            else None
        )
        return page, next_cursor

    async def update_processing_result(
        self,
        owner_id: UUID,
        memory_id: UUID,
        *,
        status: MemoryStatus,
        search_text: str,
        updated_at: datetime,
        error_code: str | None = None,
        transcript: str | None = None,
    ) -> None:
        m = await self.get(owner_id, memory_id)
        if m is None:
            return
        self._items[memory_id] = replace(
            m,
            status=status,
            search_text=search_text,
            updated_at=updated_at,
            error_code=error_code,
            transcript=transcript if transcript is not None else m.transcript,
        )

    async def update_text(
        self,
        owner_id: UUID,
        memory_id: UUID,
        *,
        text: str | None,
        transcript: str | None,
        search_text: str,
        status: MemoryStatus,
        updated_at: datetime,
    ) -> None:
        m = await self.get(owner_id, memory_id)
        if m is None:
            return
        self._items[memory_id] = replace(
            m,
            text=text if text is not None else m.text,
            transcript=transcript if transcript is not None else m.transcript,
            search_text=search_text,
            status=status,
            error_code=None,
            updated_at=updated_at,
        )

    async def set_status(
        self,
        owner_id: UUID,
        memory_id: UUID,
        *,
        status: MemoryStatus,
        updated_at: datetime,
        error_code: str | None = None,
    ) -> None:
        m = await self.get(owner_id, memory_id)
        if m is None:
            return
        self._items[memory_id] = replace(
            m, status=status, updated_at=updated_at, error_code=error_code
        )

    async def delete(self, owner_id: UUID, memory_id: UUID) -> int:
        m = await self.get(owner_id, memory_id)
        if m is None:
            return 0
        del self._items[memory_id]
        return 1

    async def delete_all_for_owner(self, owner_id: UUID) -> int:
        to_del = [mid for mid, m in self._items.items() if m.owner_id == owner_id]
        for mid in to_del:
            del self._items[mid]
        return len(to_del)


class InMemoryPassageRepository:
    def __init__(self) -> None:
        self._by_memory: dict[tuple[UUID, UUID], list[TextPassage]] = {}

    async def replace_for_memory(
        self, owner_id: UUID, memory_id: UUID, passages: Sequence[TextPassage]
    ) -> None:
        self._by_memory[(owner_id, memory_id)] = sorted(passages, key=lambda p: p.position)

    async def list_for_memory(self, owner_id: UUID, memory_id: UUID) -> list[TextPassage]:
        return list(self._by_memory.get((owner_id, memory_id), ()))

    async def get_many(
        self, owner_id: UUID, passage_ids: Collection[UUID]
    ) -> dict[UUID, TextPassage]:
        wanted = set(passage_ids)
        found: dict[UUID, TextPassage] = {}
        for (oid, _), plist in self._by_memory.items():
            if oid != owner_id:
                continue
            for p in plist:
                if p.passage_id in wanted:
                    found[p.passage_id] = p
        return found

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> int:
        removed = self._by_memory.pop((owner_id, memory_id), [])
        return len(removed)

    async def delete_all_for_owner(self, owner_id: UUID) -> int:
        keys = [k for k in self._by_memory if k[0] == owner_id]
        return sum(len(self._by_memory.pop(k)) for k in keys)


class InMemoryItemSightingLookup:
    def __init__(self) -> None:
        self._items: dict[tuple[UUID, str], list[ItemSighting]] = {}

    def add(self, owner_id: UUID, sighting: ItemSighting) -> None:
        bucket = self._items.setdefault((owner_id, sighting.item_key), [])
        bucket.append(sighting)
        bucket.sort(key=lambda s: s.sighted_at, reverse=True)

    async def list_by_key(self, owner_id: UUID, item_key: str) -> list[ItemSighting]:
        return list(self._items.get((owner_id, item_key), ()))


class _HealthyReadiness:
    async def check_readiness(self) -> dict[str, bool]:
        return {"postgres": True, "mongodb": True, "redis": True}


def build_in_memory_app(
    settings: Settings,
    *,
    max_pending_requests: int = 20,
    storage_dir: Path | None = None,
    clock: Clock | None = None,
) -> tuple[FastAPI, LocalAuthProvider, InMemoryProfileRepository, InMemoryCareLinkRepository]:
    """Assemble the real FastAPI app backed by in-memory repos for fast API tests."""
    cfg = settings.model_copy(update={"max_pending_link_requests": max_pending_requests})
    assert cfg.local_jwt_secret is not None
    secret = cfg.local_jwt_secret.get_secret_value()
    resolved_clock: Clock = clock if clock is not None else FixedClock(datetime.now(UTC))
    auth_provider = LocalAuthProvider(
        jwt_secret=secret,
        audience=cfg.jwt_audience,
        access_ttl_s=cfg.access_token_ttl_s,
        refresh_ttl_s=cfg.refresh_token_ttl_s,
        clock=resolved_clock,
    )
    profiles = InMemoryProfileRepository()
    links = InMemoryCareLinkRepository(profiles)
    memories = InMemoryMemoryRepository()
    passages = InMemoryPassageRepository()
    semantic_index = FakeSemanticIndex()
    speech_recognizer = FakeSpeechRecognizer()
    item_lookup = InMemoryItemSightingLookup()
    files = LocalFileStorage(storage_dir or Path(tempfile.mkdtemp(prefix="memora_test_")))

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
        memories=memories,
        passages=passages,
        semantic_index=semantic_index,
        speech_recognizer=speech_recognizer,
        item_lookup=item_lookup,
        file_storage=files,
        eager_jobs=True,
        clock=resolved_clock,
    )
    app.state.test_memories = memories
    app.state.test_passages = passages
    app.state.test_speech = speech_recognizer
    app.state.test_item_lookup = item_lookup
    app.state.test_clock = resolved_clock
    return app, auth_provider, profiles, links
