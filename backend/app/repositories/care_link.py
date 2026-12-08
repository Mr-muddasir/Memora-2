"""Care link repository backed by Postgres `care_links` (PRD §7.1, FR-M2-01..12)."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from sqlalchemy import CursorResult, RowMapping, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.enums import LinkStatus, Role
from app.domain.errors import ConflictError, Messages
from app.domain.models import CareLink


class CareLinkRepository(Protocol):
    """Port for reading and updating care link records."""

    async def has_active_link(self, patient_id: UUID, member_id: UUID) -> bool: ...

    async def has_open_link(self, patient_id: UUID, member_id: UUID) -> bool: ...

    async def count_pending_by_member(self, member_id: UUID) -> int: ...

    async def create(self, link: CareLink) -> None: ...

    async def get_by_id(self, link_id: UUID) -> CareLink | None: ...

    async def list_for_user(self, user_id: UUID) -> list[CareLink]: ...

    async def update_status(
        self,
        link_id: UUID,
        status: LinkStatus,
        *,
        responded_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> None: ...

    async def end_all_for_user(self, user_id: UUID, ended_at: datetime) -> int: ...


def _row_to_link(row: RowMapping) -> CareLink:
    """Map a SQLAlchemy `care_links` row (with joined profile names) to a `CareLink`."""
    return CareLink(
        link_id=row["link_id"],
        patient_id=row["patient_id"],
        member_id=row["member_id"],
        requester_role=Role(row["requester_role"]),
        status=LinkStatus(row["status"]),
        requested_at=row["requested_at"],
        responded_at=row["responded_at"],
        ended_at=row["ended_at"],
        patient_name=str(row.get("patient_name") or ""),
        member_name=str(row.get("member_name") or ""),
    )


class PostgresCareLinkRepository:
    """Async SQLAlchemy 2.x repository for `care_links`."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Store the async SQLAlchemy session factory."""
        self._sessions = session_factory

    async def has_active_link(self, patient_id: UUID, member_id: UUID) -> bool:
        """Return True if an `active` link exists between patient and member."""
        async with self._sessions() as session:
            val = await session.scalar(
                text(
                    "SELECT 1 FROM care_links "
                    "WHERE patient_id = :patient_id AND member_id = :member_id "
                    "AND status = 'active' LIMIT 1"
                ),
                {"patient_id": patient_id, "member_id": member_id},
            )
        return val is not None

    async def has_open_link(self, patient_id: UUID, member_id: UUID) -> bool:
        """Return True if a `pending` or `active` link already exists."""
        async with self._sessions() as session:
            val = await session.scalar(
                text(
                    "SELECT 1 FROM care_links "
                    "WHERE patient_id = :patient_id AND member_id = :member_id "
                    "AND status IN ('pending', 'active') LIMIT 1"
                ),
                {"patient_id": patient_id, "member_id": member_id},
            )
        return val is not None

    async def count_pending_by_member(self, member_id: UUID) -> int:
        """Count outbound pending requests sent by `member_id` for spam throttling."""
        async with self._sessions() as session:
            count = await session.scalar(
                text(
                    "SELECT COUNT(*) FROM care_links "
                    "WHERE member_id = :member_id AND status = 'pending'"
                ),
                {"member_id": member_id},
            )
        return int(count or 0)

    async def create(self, link: CareLink) -> None:
        """Insert a new care link row, raising `ConflictError` on duplicate open links."""
        async with self._sessions() as session:
            try:
                await session.execute(
                    text(
                        "INSERT INTO care_links "
                        "(link_id, patient_id, member_id, requester_role, status, requested_at) "
                        "VALUES (:link_id, :patient_id, :member_id, :requester_role, :status, "
                        ":requested_at)"
                    ),
                    {
                        "link_id": link.link_id,
                        "patient_id": link.patient_id,
                        "member_id": link.member_id,
                        "requester_role": link.requester_role.value,
                        "status": link.status.value,
                        "requested_at": link.requested_at,
                    },
                )
                await session.commit()
            except IntegrityError as exc:
                # Unique partial index in Postgres prevents duplicate pending/active links.
                await session.rollback()
                raise ConflictError(Messages.LINK_ALREADY_EXISTS) from exc

    async def get_by_id(self, link_id: UUID) -> CareLink | None:
        """Fetch one care link joined with patient and member display names."""
        async with self._sessions() as session:
            row = (
                (
                    await session.execute(
                        text(
                            "SELECT cl.*, p.name AS patient_name, m.name AS member_name "
                            "FROM care_links cl "
                            "JOIN profiles p ON p.user_id = cl.patient_id "
                            "JOIN profiles m ON m.user_id = cl.member_id "
                            "WHERE cl.link_id = :link_id"
                        ),
                        {"link_id": link_id},
                    )
                )
                .mappings()
                .first()
            )
        return _row_to_link(row) if row is not None else None

    async def list_for_user(self, user_id: UUID) -> list[CareLink]:
        """List all care links involving `user_id`, newest request first."""
        async with self._sessions() as session:
            rows = (
                (
                    await session.execute(
                        text(
                            "SELECT cl.*, p.name AS patient_name, m.name AS member_name "
                            "FROM care_links cl "
                            "JOIN profiles p ON p.user_id = cl.patient_id "
                            "JOIN profiles m ON m.user_id = cl.member_id "
                            "WHERE cl.patient_id = :uid OR cl.member_id = :uid "
                            "ORDER BY cl.requested_at DESC"
                        ),
                        {"uid": user_id},
                    )
                )
                .mappings()
                .all()
            )
        return [_row_to_link(r) for r in rows]

    async def update_status(
        self,
        link_id: UUID,
        status: LinkStatus,
        *,
        responded_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> None:
        """Persist a validated state transition and optional response/end timestamps."""
        async with self._sessions() as session:
            await session.execute(
                text(
                    "UPDATE care_links SET status = :status, "
                    "responded_at = COALESCE(:responded_at, responded_at), "
                    "ended_at = COALESCE(:ended_at, ended_at) "
                    "WHERE link_id = :link_id"
                ),
                {
                    "link_id": link_id,
                    "status": status.value,
                    "responded_at": responded_at,
                    "ended_at": ended_at,
                },
            )
            await session.commit()

    async def end_all_for_user(self, user_id: UUID, ended_at: datetime) -> int:
        """End all open links for `user_id` during account deletion."""
        async with self._sessions() as session:
            result = await session.execute(
                text(
                    "UPDATE care_links SET status = 'ended', ended_at = :ended_at "
                    "WHERE (patient_id = :uid OR member_id = :uid) "
                    "AND status IN ('pending', 'active')"
                ),
                {"uid": user_id, "ended_at": ended_at},
            )
            await session.commit()
            assert isinstance(result, CursorResult)  # noqa: S101
            return int(result.rowcount or 0)
