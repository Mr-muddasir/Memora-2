"""Owner-scoped repository base class for MongoDB collections (PRD §6, §13).

Defence in depth: every query, update and delete MUST include `owner_id`.
There is no method on this base class that queries across owners.
User-supplied filter values are also checked to reject Mongo `$` operators.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from pymongo.asynchronous.collection import AsyncCollection

from app.domain.errors import ValidationFailedError


def reject_mongo_operators(value: Any) -> None:
    """Reject any mapping key starting with `$` or containing `.` (NoSQL injection guard)."""
    if isinstance(value, Mapping):
        for key, child in value.items():
            if not isinstance(key, str) or key.startswith("$") or "." in key:
                raise ValidationFailedError("Invalid filter input.")
            reject_mongo_operators(child)
    elif isinstance(value, list | tuple):
        for item in value:
            reject_mongo_operators(item)


class OwnerScopedMongoRepository:
    """Base repository that enforces `owner_id` on every MongoDB operation."""

    def __init__(self, collection: AsyncCollection[dict[str, Any]]) -> None:
        self._collection = collection

    @staticmethod
    def _scoped_filter(owner_id: UUID, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Build a filter that always binds `owner_id` and cannot be overridden by `extra`."""
        query: dict[str, Any] = {}
        if extra:
            for key, val in extra.items():
                if key == "owner_id":
                    raise ValidationFailedError("owner_id cannot be overridden in extra filter.")
                query[key] = val
        query["owner_id"] = str(owner_id)
        return query

    async def _find_one(self, owner_id: UUID, doc_id: UUID) -> dict[str, Any] | None:
        return await self._collection.find_one(self._scoped_filter(owner_id, {"_id": str(doc_id)}))

    async def _find_many(
        self,
        owner_id: UUID,
        extra: Mapping[str, Any] | None = None,
        *,
        sort: list[tuple[str, int]] | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        cursor = self._collection.find(self._scoped_filter(owner_id, extra))
        if sort:
            cursor = cursor.sort(sort)
        cursor = cursor.limit(limit)
        return await cursor.to_list(length=limit)

    async def _insert_one(self, owner_id: UUID, document: dict[str, Any]) -> None:
        doc = dict(document)
        doc["owner_id"] = str(owner_id)
        await self._collection.insert_one(doc)

    async def _update_one(
        self,
        owner_id: UUID,
        doc_id: UUID,
        update: Mapping[str, Any],
    ) -> int:
        result = await self._collection.update_one(
            self._scoped_filter(owner_id, {"_id": str(doc_id)}),
            update,
        )
        return int(result.modified_count)

    async def _delete_one(self, owner_id: UUID, doc_id: UUID) -> int:
        result = await self._collection.delete_one(
            self._scoped_filter(owner_id, {"_id": str(doc_id)})
        )
        return int(result.deleted_count)

    async def _delete_all_for_owner(self, owner_id: UUID) -> int:
        """Used by repeatable account deletion jobs (FR-BE-11)."""
        result = await self._collection.delete_many(self._scoped_filter(owner_id))
        return int(result.deleted_count)
