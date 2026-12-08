"""Database and cache connections plus readiness probes (NFR-AVAIL-03).

All clients are created inside FastAPI's lifespan and stored on `app.state` so
there are no global mutable singletons and shutdown cleanly closes pools.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.common.logging import get_logger
from app.config import Settings

_log = get_logger(__name__)


@dataclass(slots=True)
class DataStores:
    """Container holding the open async database and cache clients."""

    pg_engine: AsyncEngine
    pg_session_factory: async_sessionmaker[AsyncSession]
    mongo_client: AsyncMongoClient[dict[str, Any]]
    mongo_db: AsyncDatabase[dict[str, Any]]
    redis: Redis

    async def close(self) -> None:
        """Close Postgres, MongoDB, and Redis connection pools cleanly on shutdown."""
        await self.pg_engine.dispose()
        await self.mongo_client.close()
        await self.redis.aclose()

    async def check_readiness(self) -> dict[str, bool]:
        """Ping Postgres, MongoDB and Redis. Never raises; returns per-store status."""
        return {
            "postgres": await self._ping_postgres(),
            "mongodb": await self._ping_mongo(),
            "redis": await self._ping_redis(),
        }

    async def _ping_postgres(self) -> bool:
        """Run a lightweight `SELECT 1` to verify Postgres pool connectivity."""
        try:
            async with self.pg_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001
            _log.warning("readiness_postgres_failed", error_type=type(exc).__name__)
            return False
        else:
            return True

    async def _ping_mongo(self) -> bool:
        """Send a MongoDB `ping` command to verify replica/server reachability."""
        try:
            await self.mongo_db.command("ping")
        except Exception as exc:  # noqa: BLE001
            _log.warning("readiness_mongo_failed", error_type=type(exc).__name__)
            return False
        else:
            return True

    async def _ping_redis(self) -> bool:
        """Send a Redis `PING` to verify rate-limiter cache availability."""
        try:
            return bool(await self.redis.ping())
        except Exception as exc:  # noqa: BLE001
            _log.warning("readiness_redis_failed", error_type=type(exc).__name__)
            return False


def create_data_stores(settings: Settings) -> DataStores:
    """Create async clients from settings (lazy connections, no network I/O yet)."""
    # Postgres: async SQLAlchemy engine with pre-ping to discard stale pooled connections.
    pg_engine = create_async_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
    )
    pg_session_factory = async_sessionmaker(pg_engine, expire_on_commit=False)

    # MongoDB: async PyMongo client with a 3-second server selection timeout.
    mongo_client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        settings.mongodb_uri.get_secret_value(),
        serverSelectionTimeoutMS=3000,
    )
    mongo_db = mongo_client[settings.mongodb_db]

    # Redis: decoded string client used for sliding-window rate limiting.
    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )
    return DataStores(
        pg_engine=pg_engine,
        pg_session_factory=pg_session_factory,
        mongo_client=mongo_client,
        mongo_db=mongo_db,
        redis=redis,
    )
