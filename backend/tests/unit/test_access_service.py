"""Tests for AccessService: owner checks, active link checks, immediate revocation (FR-M2-08)."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest

from app.domain.enums import Action, DataType, Relationship, Role
from app.domain.errors import AccessDeniedError, NotFoundError
from app.domain.models import Actor
from app.services.access import AccessService


class _FakeLinkReader:
    def __init__(self) -> None:
        self.active: set[tuple[UUID, UUID]] = set()

    async def has_active_link(self, patient_id: UUID, member_id: UUID) -> bool:
        return (patient_id, member_id) in self.active


@pytest.mark.asyncio
async def test_patient_can_access_own_data_and_not_another_patient() -> None:
    links = _FakeLinkReader()
    service = AccessService(links)
    p1 = Actor(uuid4(), Role.PATIENT)
    p2_id = uuid4()

    rel = await service.require(p1, p1.user_id, DataType.TEXT_NOTE, Action.VIEW)
    assert rel is Relationship.OWNER

    with pytest.raises(AccessDeniedError):
        await service.require(p1, p2_id, DataType.TEXT_NOTE, Action.VIEW)

    with pytest.raises(NotFoundError):
        await service.require_record(p1, p2_id, DataType.TEXT_NOTE, Action.VIEW, author_id=p2_id)


@pytest.mark.asyncio
async def test_doctor_access_stops_on_next_request_when_link_ends() -> None:
    links = _FakeLinkReader()
    service = AccessService(links)
    patient_id = uuid4()
    doctor = Actor(uuid4(), Role.DOCTOR)

    # No active link -> denied
    with pytest.raises(AccessDeniedError):
        await service.require(doctor, patient_id, DataType.TEXT_NOTE, Action.VIEW)

    # Active link -> allowed
    links.active.add((patient_id, doctor.user_id))
    rel = await service.require(doctor, patient_id, DataType.TEXT_NOTE, Action.VIEW)
    assert rel is Relationship.ACTIVE_LINK

    # Doctor never sees voice notes even with an active link
    with pytest.raises(AccessDeniedError):
        await service.require(doctor, patient_id, DataType.VOICE_NOTE, Action.VIEW)

    # Link ends -> very next request rejected (FR-M2-08)
    links.active.remove((patient_id, doctor.user_id))
    with pytest.raises(AccessDeniedError):
        await service.require(doctor, patient_id, DataType.TEXT_NOTE, Action.VIEW)


@pytest.mark.asyncio
async def test_doctor_sees_only_own_consultation_records() -> None:
    links = _FakeLinkReader()
    service = AccessService(links)
    patient_id = uuid4()
    doc_a = Actor(uuid4(), Role.DOCTOR)
    doc_b_id = uuid4()
    links.active.add((patient_id, doc_a.user_id))

    assert (
        service.author_filter(doc_a, DataType.CONSULTATION_TRANSCRIPT, Action.VIEW) == doc_a.user_id
    )
    assert service.author_filter(doc_a, DataType.TEXT_NOTE, Action.VIEW) is None

    # Own transcript -> allowed
    await service.require_record(
        doc_a, patient_id, DataType.CONSULTATION_TRANSCRIPT, Action.VIEW, author_id=doc_a.user_id
    )
    # Another doctor's transcript -> hidden as 404 NotFoundError
    with pytest.raises(NotFoundError):
        await service.require_record(
            doc_a, patient_id, DataType.CONSULTATION_TRANSCRIPT, Action.VIEW, author_id=doc_b_id
        )
