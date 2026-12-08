"""Tests for rate limiting, cursor pagination, clock, and owner-scoped Mongo base."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.common.clock import FixedClock
from app.common.pagination import Cursor
from app.common.rate_limit import MemoryCounterStore, RateLimit, RateLimiter
from app.domain.errors import RateLimitedError, ValidationFailedError
from app.repositories.base import OwnerScopedMongoRepository, reject_mongo_operators


@pytest.mark.asyncio
async def test_rate_limiter_enforces_bucket_limit() -> None:
    limiter = RateLimiter(MemoryCounterStore(), {"auth": RateLimit.parse("2/minute")})
    await limiter.hit("auth", "127.0.0.1")
    await limiter.hit("auth", "127.0.0.1")
    with pytest.raises(RateLimitedError):
        await limiter.hit("auth", "127.0.0.1")
    # Different IP has its own bucket
    await limiter.hit("auth", "10.0.0.2")


def test_rate_limit_parse_rejects_bad_specs() -> None:
    with pytest.raises(ValueError, match="Invalid rate limit"):
        RateLimit.parse("0/minute")
    with pytest.raises(ValueError, match="Invalid rate limit"):
        RateLimit.parse("10/week")


def test_cursor_roundtrip_and_rejects_malformed() -> None:
    now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    uid = uuid4()
    encoded = Cursor(at=now, id=uid).encode()
    decoded = Cursor.decode(encoded)
    assert decoded == Cursor(at=now, id=uid)

    for bad in ("", "not-base64!!!", "e30", "a" * 205):
        with pytest.raises(ValidationFailedError):
            Cursor.decode(bad)


def test_fixed_clock_requires_timezone() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        FixedClock(datetime(2026, 12, 8, 12, 0))  # noqa: DTZ001
    t1 = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
    clock = FixedClock(t1)
    assert clock.now() == t1


def test_reject_mongo_operators() -> None:
    reject_mongo_operators({"type": "text_note", "tags": ["a", "b"]})
    with pytest.raises(ValidationFailedError):
        reject_mongo_operators({"$ne": None})
    with pytest.raises(ValidationFailedError):
        reject_mongo_operators({"nested": {"$gt": 0}})
    with pytest.raises(ValidationFailedError):
        reject_mongo_operators({"a.b": 1})


@pytest.mark.asyncio
async def test_owner_scoped_mongo_repository_always_binds_owner() -> None:
    collection = AsyncMock()
    collection.find_one = AsyncMock(return_value={"_id": "1"})
    repo = OwnerScopedMongoRepository(collection)
    owner = uuid4()
    doc_id = uuid4()

    await repo._find_one(owner, doc_id)
    collection.find_one.assert_awaited_once_with({"_id": str(doc_id), "owner_id": str(owner)})

    with pytest.raises(ValidationFailedError):
        repo._scoped_filter(owner, {"owner_id": str(uuid4())})

    doc: dict[str, Any] = {"_id": str(doc_id), "owner_id": str(uuid4())}
    await repo._insert_one(owner, doc)
    inserted = collection.insert_one.call_args.args[0]
    assert inserted["owner_id"] == str(owner)
