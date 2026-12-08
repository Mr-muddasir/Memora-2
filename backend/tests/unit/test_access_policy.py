"""Exhaustive table-driven tests for SRDS Table 2.2 (PRD §6, FR-M1-18, FR-BE-03).

Tests every combination of (Role, Relationship, DataType, Action, is_author).
"""

from __future__ import annotations

import pytest

from app.domain.access_policy import can, requires_authorship
from app.domain.enums import Action, DataType, Relationship, Role

# Expected allowed (Role, Relationship, DataType, Action, is_author) tuples.
# Built independently from SRDS Table 2.2 so any drift in `access_policy.py` fails.
_A = Action
_D = DataType
_R = Role
_REL = Relationship

_ALLOWED: set[tuple[Role, Relationship, DataType, Action, bool]] = set()


def _allow(
    role: Role,
    rel: Relationship,
    data_type: DataType,
    actions: list[Action],
    *,
    own_only: bool = False,
) -> None:
    for action in actions:
        _ALLOWED.add((role, rel, data_type, action, True))
        if not own_only:
            _ALLOWED.add((role, rel, data_type, action, False))


# Role: Patient acting on own data
_allow(_R.PATIENT, _REL.OWNER, _D.TEXT_NOTE, [_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH])
_allow(_R.PATIENT, _REL.OWNER, _D.VOICE_NOTE, [_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH])
_allow(_R.PATIENT, _REL.OWNER, _D.PHOTO, [_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH])
_allow(
    _R.PATIENT,
    _REL.OWNER,
    _D.CONSULTATION_TRANSCRIPT,
    [_A.CREATE, _A.VIEW, _A.DELETE, _A.SEARCH, _A.ASK],
)
_allow(_R.PATIENT, _REL.OWNER, _D.CARE_NOTE, [_A.VIEW, _A.DELETE, _A.SEARCH, _A.ASK])
_allow(_R.PATIENT, _REL.OWNER, _D.HEALTH_READING, [_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE])
_allow(_R.PATIENT, _REL.OWNER, _D.READING_REPORT, [_A.CREATE])
_allow(
    _R.PATIENT,
    _REL.OWNER,
    _D.REMINDER,
    [_A.CREATE, _A.VIEW, _A.EDIT, _A.COMPLETE, _A.DELETE],
)

# Doctor (active link)
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.TEXT_NOTE, [_A.VIEW])
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.PHOTO, [_A.VIEW])
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.CONSULTATION_TRANSCRIPT, [_A.CREATE])
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.CONSULTATION_TRANSCRIPT, [_A.VIEW, _A.DELETE], own_only=True)
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.CARE_NOTE, [_A.CREATE])
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.CARE_NOTE, [_A.VIEW, _A.EDIT, _A.DELETE], own_only=True)
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.HEALTH_READING, [_A.VIEW])
_allow(_R.DOCTOR, _REL.ACTIVE_LINK, _D.READING_REPORT, [_A.CREATE])

# Caretaker (active link)
_allow(_R.CARETAKER, _REL.ACTIVE_LINK, _D.CONSULTATION_TRANSCRIPT, [_A.VIEW])
_allow(_R.CARETAKER, _REL.ACTIVE_LINK, _D.CARE_NOTE, [_A.VIEW])
_allow(_R.CARETAKER, _REL.ACTIVE_LINK, _D.HEALTH_READING, [_A.VIEW])
_allow(_R.CARETAKER, _REL.ACTIVE_LINK, _D.READING_REPORT, [_A.CREATE])
_allow(
    _R.CARETAKER,
    _REL.ACTIVE_LINK,
    _D.REMINDER,
    [_A.CREATE, _A.VIEW, _A.EDIT, _A.COMPLETE, _A.DELETE],
)

_ALL_CASES = [
    (role, rel, dt, act, is_author, (role, rel, dt, act, is_author) in _ALLOWED)
    for role in Role
    for rel in Relationship
    for dt in DataType
    for act in Action
    for is_author in (True, False)
]


@pytest.mark.parametrize("case", _ALL_CASES)
def test_access_matrix_cell(
    case: tuple[Role, Relationship, DataType, Action, bool, bool],
) -> None:
    role, rel, dt, act, is_author, expected = case
    assert can(role, rel, dt, act, is_author=is_author) is expected


def test_doctor_requires_authorship_on_consultation_records() -> None:
    assert requires_authorship(Role.DOCTOR, DataType.CONSULTATION_TRANSCRIPT, Action.VIEW) is True
    assert requires_authorship(Role.DOCTOR, DataType.CARE_NOTE, Action.VIEW) is True
    assert requires_authorship(Role.DOCTOR, DataType.CARE_NOTE, Action.EDIT) is True
    assert requires_authorship(Role.DOCTOR, DataType.TEXT_NOTE, Action.VIEW) is False
    assert (
        requires_authorship(Role.CARETAKER, DataType.CONSULTATION_TRANSCRIPT, Action.VIEW) is False
    )
    assert requires_authorship(Role.PATIENT, DataType.CARE_NOTE, Action.VIEW) is False
