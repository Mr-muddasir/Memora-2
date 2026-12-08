"""Owner-scoped MongoDB repository for `memories` (PRD §6, §7.2, FR-M3-15..21, FR-M10-01..07)."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from pymongo import DESCENDING
from pymongo.asynchronous.collection import AsyncCollection

from app.common.pagination import Cursor
from app.domain.enums import MemoryStatus, MemoryType, Role
from app.domain.models import Memory
from app.repositories.base import OwnerScopedMongoRepository


@dataclass(frozen=True, slots=True)
class MemoryListQuery:
    """Combined AND filters for listing a patient's memories (FR-M10-03..06, FR-M10-18)."""

    allowed_types: frozenset[MemoryType]
    memory_type: MemoryType | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    item_name: str | None = None
    consultation_author_id: UUID | None = None
    cursor: Cursor | None = None
    limit: int = 20


class MemoryRepository(Protocol):
    """Port for owner-scoped CRUD and cursor-paginated queries on `memories`."""

    async def create(self, memory: Memory) -> None: ...

    async def get(self, owner_id: UUID, memory_id: UUID) -> Memory | None: ...

    async def get_many(
        self, owner_id: UUID, memory_ids: Collection[UUID]
    ) -> dict[UUID, Memory]: ...

    async def find_by_id_unscoped_owner(self, memory_id: UUID) -> UUID | None:
        """Look up ONLY `owner_id` for a `memory_id` so `AccessService` can run first.

        Never returns content; every subsequent read/write binds `owner_id`.
        """
        ...

    async def list_for_owner(
        self, owner_id: UUID, query: MemoryListQuery
    ) -> tuple[list[Memory], Cursor | None]: ...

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
    ) -> None: ...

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
    ) -> None: ...

    async def set_status(
        self,
        owner_id: UUID,
        memory_id: UUID,
        *,
        status: MemoryStatus,
        updated_at: datetime,
        error_code: str | None = None,
    ) -> None: ...

    async def delete(self, owner_id: UUID, memory_id: UUID) -> int: ...

    async def delete_all_for_owner(self, owner_id: UUID) -> int: ...


def _ensure_utc(dt: datetime | None) -> datetime | None:
    """Attach UTC tzinfo to naive datetimes returned by MongoDB drivers."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _doc_to_memory(doc: Mapping[str, Any]) -> Memory:
    """Convert a MongoDB `memories` document into a `Memory` domain model."""
    created = _ensure_utc(doc["created_at"])
    updated = _ensure_utc(doc["updated_at"])
    assert created is not None  # noqa: S101
    assert updated is not None  # noqa: S101
    return Memory(
        memory_id=UUID(str(doc["_id"])),
        owner_id=UUID(str(doc["owner_id"])),
        author_id=UUID(str(doc["author_id"])),
        author_role=Role(str(doc["author_role"])),
        memory_type=MemoryType(str(doc["type"])),
        status=MemoryStatus(str(doc["status"])),
        created_at=created,
        updated_at=updated,
        search_text=str(doc.get("search_text") or ""),
        error_code=doc.get("error_code"),
        text=doc.get("text"),
        audio_ref=doc.get("audio_ref"),
        transcript=doc.get("transcript"),
        duration_s=float(doc["duration_s"]) if doc.get("duration_s") is not None else None,
        photo_ref=doc.get("photo_ref"),
        thumbnail_ref=doc.get("thumbnail_ref"),
        place_label=doc.get("place_label"),
        sighted_at=_ensure_utc(doc.get("sighted_at")),
    )


def _memory_to_doc(memory: Memory) -> dict[str, Any]:
    """Serialize a `Memory` domain model into a MongoDB document dict."""
    return {
        "_id": str(memory.memory_id),
        "owner_id": str(memory.owner_id),
        "author_id": str(memory.author_id),
        "author_role": memory.author_role.value,
        "type": memory.memory_type.value,
        "status": memory.status.value,
        "error_code": memory.error_code,
        "created_at": memory.created_at,
        "updated_at": memory.updated_at,
        "search_text": memory.search_text,
        "text": memory.text,
        "audio_ref": memory.audio_ref,
        "transcript": memory.transcript,
        "duration_s": memory.duration_s,
        "photo_ref": memory.photo_ref,
        "thumbnail_ref": memory.thumbnail_ref,
        "place_label": memory.place_label,
        "sighted_at": memory.sighted_at,
    }


class MongoMemoryRepository(OwnerScopedMongoRepository):
    """MongoDB implementation enforcing `owner_id` on all data operations."""

    def __init__(self, collection: AsyncCollection[dict[str, Any]]) -> None:
        super().__init__(collection)

    async def ensure_indexes(self) -> None:
        """Create owner-scoped compound indexes for timeline listing and type filtering."""
        await self._collection.create_index([("owner_id", 1), ("created_at", DESCENDING)])
        await self._collection.create_index(
            [("owner_id", 1), ("type", 1), ("created_at", DESCENDING)]
        )

    async def create(self, memory: Memory) -> None:
        """Insert a new memory document scoped to `memory.owner_id`."""
        await self._insert_one(memory.owner_id, _memory_to_doc(memory))

    async def get(self, owner_id: UUID, memory_id: UUID) -> Memory | None:
        """Fetch one memory by `(owner_id, memory_id)`."""
        doc = await self._find_one(owner_id, memory_id)
        return _doc_to_memory(doc) if doc is not None else None

    async def get_many(self, owner_id: UUID, memory_ids: Collection[UUID]) -> dict[UUID, Memory]:
        """Batch-fetch multiple memories within `owner_id` (used by search hydration)."""
        if not memory_ids:
            return {}
        ids = [str(mid) for mid in set(memory_ids)]
        docs = await self._find_many(
            owner_id,
            {"_id": {"$in": ids}},
            limit=len(ids),
        )
        return {m.memory_id: m for d in docs for m in (_doc_to_memory(d),)}

    async def find_by_id_unscoped_owner(self, memory_id: UUID) -> UUID | None:
        """Project ONLY `owner_id` for a memory ID so `AccessService` can authorize first."""
        doc = await self._collection.find_one({"_id": str(memory_id)}, projection={"owner_id": 1})
        if doc is None or "owner_id" not in doc:
            return None
        return UUID(str(doc["owner_id"]))

    async def list_for_owner(
        self, owner_id: UUID, query: MemoryListQuery
    ) -> tuple[list[Memory], Cursor | None]:
        """Query `owner_id`'s memories with role, type, date, item, and cursor filters."""
        # Intersect allowed types (from access policy) with any user-selected `?type=` filter.
        effective_types = _effective_types(query.allowed_types, query.memory_type)
        if not effective_types:
            return [], None

        # Build an AND list starting with type + optional consultation-author restriction.
        clauses: list[dict[str, Any]] = [_type_and_author_clause(effective_types, query)]
        if query.date_from is not None:
            clauses.append({"created_at": {"$gte": query.date_from}})
        if query.date_to is not None:
            clauses.append({"created_at": {"$lte": query.date_to}})
        if query.item_name:
            # Escape regex metacharacters to prevent ReDoS or invalid-pattern errors.
            escaped = re.escape(query.item_name.strip().lower())
            clauses.append({"type": MemoryType.PHOTO.value, "search_text": {"$regex": escaped}})
        if query.cursor is not None:
            # Keyset pagination: items older than cursor, or same timestamp with smaller ID.
            c = query.cursor
            clauses.append(
                {
                    "$or": [
                        {"created_at": {"$lt": c.at}},
                        {"created_at": c.at, "_id": {"$lt": str(c.id)}},
                    ]
                }
            )

        extra: dict[str, Any] = {"$and": clauses} if len(clauses) > 1 else clauses[0]
        # Fetch `limit + 1` rows so we know whether a next page exists without a COUNT(*) query.
        docs = await self._find_many(
            owner_id,
            extra,
            sort=[("created_at", DESCENDING), ("_id", DESCENDING)],
            limit=query.limit + 1,
        )
        items = [_doc_to_memory(d) for d in docs[: query.limit]]
        next_cursor = (
            Cursor(at=items[-1].created_at, id=items[-1].memory_id)
            if len(docs) > query.limit and items
            else None
        )
        return items, next_cursor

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
        """Persist background processing output (`ready` or `failed`) for one memory."""
        fields: dict[str, Any] = {
            "status": status.value,
            "search_text": search_text,
            "error_code": error_code,
            "updated_at": updated_at,
        }
        if transcript is not None:
            fields["transcript"] = transcript
        await self._update_one(owner_id, memory_id, {"$set": fields})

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
        """Save edited text/transcript and reset status to `processing` for re-indexing."""
        fields: dict[str, Any] = {
            "search_text": search_text,
            "status": status.value,
            "error_code": None,
            "updated_at": updated_at,
        }
        if text is not None:
            fields["text"] = text
        if transcript is not None:
            fields["transcript"] = transcript
        await self._update_one(owner_id, memory_id, {"$set": fields})

    async def set_status(
        self,
        owner_id: UUID,
        memory_id: UUID,
        *,
        status: MemoryStatus,
        updated_at: datetime,
        error_code: str | None = None,
    ) -> None:
        """Update only a memory's processing status and error code (used by retry)."""
        await self._update_one(
            owner_id,
            memory_id,
            {"$set": {"status": status.value, "error_code": error_code, "updated_at": updated_at}},
        )

    async def delete(self, owner_id: UUID, memory_id: UUID) -> int:
        """Delete a single memory document owned by `owner_id`."""
        return await self._delete_one(owner_id, memory_id)

    async def delete_all_for_owner(self, owner_id: UUID) -> int:
        """Delete all memory documents owned by `owner_id` (used on account deletion)."""
        return await self._delete_all_for_owner(owner_id)


def _effective_types(
    allowed: frozenset[MemoryType], requested: MemoryType | None
) -> frozenset[MemoryType]:
    """Intersect caller-permitted memory types with an optional requested type filter."""
    if requested is None:
        return allowed
    return frozenset({requested}) if requested in allowed else frozenset()


def _type_and_author_clause(
    effective_types: Sequence[MemoryType] | frozenset[MemoryType],
    query: MemoryListQuery,
) -> dict[str, Any]:
    """Enforce FR-M10-18: when `consultation_author_id` is set (Doctor),
    consultation records must match `author_id`, while other allowed types need not."""
    if query.consultation_author_id is None:
        return {"type": {"$in": [t.value for t in effective_types]}}

    non_consult = [t.value for t in effective_types if not t.is_consultation_record]
    consult = [t.value for t in effective_types if t.is_consultation_record]
    or_branches: list[dict[str, Any]] = []
    if non_consult:
        or_branches.append({"type": {"$in": non_consult}})
    if consult:
        or_branches.append(
            {
                "type": {"$in": consult},
                "author_id": str(query.consultation_author_id),
            }
        )
    return {"$or": or_branches} if len(or_branches) > 1 else or_branches[0]
