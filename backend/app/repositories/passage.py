"""Owner-scoped MongoDB repository for `text_passages` (PRD §7.2, FR-M4-08/09)."""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any, Protocol
from uuid import UUID

from pymongo.asynchronous.collection import AsyncCollection

from app.domain.models import TextPassage
from app.repositories.base import OwnerScopedMongoRepository


class PassageRepository(Protocol):
    """Port for storing and querying owner-scoped text passages."""

    async def replace_for_memory(
        self, owner_id: UUID, memory_id: UUID, passages: Sequence[TextPassage]
    ) -> None: ...

    async def list_for_memory(self, owner_id: UUID, memory_id: UUID) -> list[TextPassage]: ...

    async def get_many(
        self, owner_id: UUID, passage_ids: Collection[UUID]
    ) -> dict[UUID, TextPassage]: ...

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> int: ...

    async def delete_all_for_owner(self, owner_id: UUID) -> int: ...


def _doc_to_passage(doc: Mapping[str, Any]) -> TextPassage:
    """Convert a MongoDB `text_passages` document into a `TextPassage` domain model."""
    rep = doc.get("representation_ref")
    return TextPassage(
        passage_id=UUID(str(doc["_id"])),
        owner_id=UUID(str(doc["owner_id"])),
        memory_id=UUID(str(doc["memory_id"])),
        position=int(doc["position"]),
        text=str(doc["text"]),
        representation_ref=UUID(str(rep)) if rep else None,
    )


class MongoPassageRepository(OwnerScopedMongoRepository):
    """MongoDB implementation of `PassageRepository`, always scoped by `owner_id`."""

    def __init__(self, collection: AsyncCollection[dict[str, Any]]) -> None:
        super().__init__(collection)

    async def ensure_indexes(self) -> None:
        """Create the compound `(owner_id, memory_id, position)` index if missing."""
        await self._collection.create_index([("owner_id", 1), ("memory_id", 1), ("position", 1)])

    async def replace_for_memory(
        self, owner_id: UUID, memory_id: UUID, passages: Sequence[TextPassage]
    ) -> None:
        """Idempotently replace all passages belonging to a single memory."""
        await self.delete_for_memory(owner_id, memory_id)
        for p in passages:
            await self._insert_one(
                owner_id,
                {
                    "_id": str(p.passage_id),
                    "memory_id": str(memory_id),
                    "position": p.position,
                    "text": p.text,
                    "representation_ref": (
                        str(p.representation_ref) if p.representation_ref else None
                    ),
                },
            )

    async def list_for_memory(self, owner_id: UUID, memory_id: UUID) -> list[TextPassage]:
        """Return all passages for `memory_id` in reading order (`position` ascending)."""
        docs = await self._find_many(
            owner_id,
            {"memory_id": str(memory_id)},
            sort=[("position", 1)],
            limit=1000,
        )
        return [_doc_to_passage(d) for d in docs]

    async def get_many(
        self, owner_id: UUID, passage_ids: Collection[UUID]
    ) -> dict[UUID, TextPassage]:
        """Batch-fetch passages by ID within `owner_id` for search result hydration."""
        if not passage_ids:
            return {}
        ids = [str(pid) for pid in set(passage_ids)]
        docs = await self._find_many(
            owner_id,
            {"_id": {"$in": ids}},
            limit=len(ids),
        )
        return {p.passage_id: p for d in docs for p in (_doc_to_passage(d),)}

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> int:
        """Delete all passages belonging to a single memory."""
        res = await self._collection.delete_many(
            self._scoped_filter(owner_id, {"memory_id": str(memory_id)})
        )
        return int(res.deleted_count)

    async def delete_all_for_owner(self, owner_id: UUID) -> int:
        """Delete every passage owned by `owner_id` (used on account deletion)."""
        return await self._delete_all_for_owner(owner_id)
