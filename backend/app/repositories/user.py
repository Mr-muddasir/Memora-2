"""Profile repository backed by Postgres `profiles` (PRD §7.1, FR-M1-10/15/19)."""

from __future__ import annotations

from collections.abc import Collection
from datetime import datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.enums import Role
from app.domain.models import Profile


class ProfileRepository(Protocol):
    """Port for persisting user profiles and LLM consent timestamps."""

    async def create(
        self, *, user_id: UUID, name: str, role: Role, created_at: datetime
    ) -> None: ...

    async def get_by_id(self, user_id: UUID, *, email: str = "") -> Profile | None: ...

    async def get_names_by_ids(self, user_ids: Collection[UUID]) -> dict[UUID, str]: ...

    async def update_name(self, user_id: UUID, name: str) -> None: ...

    async def record_llm_consent(self, user_id: UUID, consented_at: datetime) -> None: ...

    async def delete(self, user_id: UUID) -> None: ...


class PostgresProfileRepository:
    """Async SQLAlchemy 2.x repository using strictly parameterized queries."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Store the async SQLAlchemy session factory."""
        self._sessions = session_factory

    async def create(self, *, user_id: UUID, name: str, role: Role, created_at: datetime) -> None:
        """Insert a newly registered user's immutable role and display name."""
        async with self._sessions() as session:
            await session.execute(
                text(
                    "INSERT INTO profiles (user_id, name, role, created_at) "
                    "VALUES (:user_id, :name, :role, :created_at)"
                ),
                {
                    "user_id": user_id,
                    "name": name,
                    "role": role.value,
                    "created_at": created_at,
                },
            )
            await session.commit()

    async def get_by_id(self, user_id: UUID, *, email: str = "") -> Profile | None:
        """Load one user profile by `user_id`, returning None if absent."""
        async with self._sessions() as session:
            row = (
                (
                    await session.execute(
                        text(
                            "SELECT user_id, name, role, llm_consent_at, created_at "
                            "FROM profiles WHERE user_id = :user_id"
                        ),
                        {"user_id": user_id},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return Profile(
            user_id=row["user_id"],
            name=row["name"],
            email=email,
            role=Role(row["role"]),
            llm_consent_at=row["llm_consent_at"],
            created_at=row["created_at"],
        )

    async def get_names_by_ids(self, user_ids: Collection[UUID]) -> dict[UUID, str]:
        """Batch-resolve display names for a set of user IDs (avoids N+1 lookups)."""
        if not user_ids:
            return {}
        # Expanding bindparam lets SQLAlchemy safely bind a variable-length `IN (...)` list.
        stmt = text("SELECT user_id, name FROM profiles WHERE user_id IN :ids").bindparams(
            bindparam("ids", expanding=True)
        )
        async with self._sessions() as session:
            rows = (await session.execute(stmt, {"ids": list(set(user_ids))})).mappings().all()
        return {row["user_id"]: str(row["name"]) for row in rows}

    async def update_name(self, user_id: UUID, name: str) -> None:
        """Update the user's display name."""
        async with self._sessions() as session:
            await session.execute(
                text("UPDATE profiles SET name = :name WHERE user_id = :user_id"),
                {"user_id": user_id, "name": name},
            )
            await session.commit()

    async def record_llm_consent(self, user_id: UUID, consented_at: datetime) -> None:
        """Stamp the UTC time when a Patient consented to cloud LLM Q&A."""
        async with self._sessions() as session:
            await session.execute(
                text("UPDATE profiles SET llm_consent_at = :consented_at WHERE user_id = :user_id"),
                {"user_id": user_id, "consented_at": consented_at},
            )
            await session.commit()

    async def delete(self, user_id: UUID) -> None:
        """Delete the user's profile row during account deletion."""
        async with self._sessions() as session:
            await session.execute(
                text("DELETE FROM profiles WHERE user_id = :user_id"),
                {"user_id": user_id},
            )
            await session.commit()
