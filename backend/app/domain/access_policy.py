"""Access policy: SRDS Table 2.2 expressed as data (PRD §6).

The table lists, per role and data type, which actions are allowed and whether
the actor must be the author of the record. `can()` is the single decision
function; `AccessService` supplies the relationship and authorship facts.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from app.domain.enums import Action, DataType, Relationship, Role


@dataclass(frozen=True, slots=True)
class Grant:
    """One allowed action. `own_only` means the actor must be the record's author."""

    action: Action
    own_only: bool = False


def _grants(*actions: Action, own_only: bool = False) -> frozenset[Grant]:
    return frozenset(Grant(action, own_only) for action in actions)


_A = Action
_D = DataType

# Patient acting on their own data (relationship OWNER).
_PATIENT_POLICY: Mapping[DataType, frozenset[Grant]] = MappingProxyType(
    {
        _D.TEXT_NOTE: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH),
        _D.VOICE_NOTE: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH),
        _D.PHOTO: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE, _A.SEARCH),
        _D.CONSULTATION_TRANSCRIPT: _grants(_A.CREATE, _A.VIEW, _A.DELETE, _A.SEARCH, _A.ASK),
        _D.CARE_NOTE: _grants(_A.VIEW, _A.DELETE, _A.SEARCH, _A.ASK),
        _D.HEALTH_READING: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.DELETE),
        _D.READING_REPORT: _grants(_A.CREATE),
        _D.REMINDER: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.COMPLETE, _A.DELETE),
    }
)

# Doctor acting through an Active link.
_DOCTOR_POLICY: Mapping[DataType, frozenset[Grant]] = MappingProxyType(
    {
        _D.TEXT_NOTE: _grants(_A.VIEW),
        _D.PHOTO: _grants(_A.VIEW),
        _D.CONSULTATION_TRANSCRIPT: _grants(_A.CREATE) | _grants(_A.VIEW, _A.DELETE, own_only=True),
        _D.CARE_NOTE: _grants(_A.CREATE) | _grants(_A.VIEW, _A.EDIT, _A.DELETE, own_only=True),
        _D.HEALTH_READING: _grants(_A.VIEW),
        _D.READING_REPORT: _grants(_A.CREATE),
    }
)

# Caretaker acting through an Active link.
_CARETAKER_POLICY: Mapping[DataType, frozenset[Grant]] = MappingProxyType(
    {
        _D.CONSULTATION_TRANSCRIPT: _grants(_A.VIEW),
        _D.CARE_NOTE: _grants(_A.VIEW),
        _D.HEALTH_READING: _grants(_A.VIEW),
        _D.READING_REPORT: _grants(_A.CREATE),
        _D.REMINDER: _grants(_A.CREATE, _A.VIEW, _A.EDIT, _A.COMPLETE, _A.DELETE),
    }
)

POLICY: Mapping[Role, Mapping[DataType, frozenset[Grant]]] = MappingProxyType(
    {
        Role.PATIENT: _PATIENT_POLICY,
        Role.DOCTOR: _DOCTOR_POLICY,
        Role.CARETAKER: _CARETAKER_POLICY,
    }
)


def _relationship_allowed(role: Role, relationship: Relationship) -> bool:
    """Patients act only on their own data; members only through an Active link."""
    if role is Role.PATIENT:
        return relationship is Relationship.OWNER
    return relationship is Relationship.ACTIVE_LINK


def can(
    role: Role,
    relationship: Relationship,
    data_type: DataType,
    action: Action,
    *,
    is_author: bool,
) -> bool:
    """Return True when `role` may perform `action` on `data_type` of a patient.

    Args:
        role: role of the acting user.
        relationship: how the actor relates to the patient who owns the data.
        data_type: kind of data being accessed.
        action: operation being attempted.
        is_author: whether the actor created the specific record. For CREATE
            and list-level checks pass True when the actor will be the author.
    """
    if not _relationship_allowed(role, relationship):
        return False
    for grant in POLICY[role].get(data_type, frozenset()):
        if grant.action is action and (is_author or not grant.own_only):
            return True
    return False


def requires_authorship(role: Role, data_type: DataType, action: Action) -> bool:
    """True when the role's grant for this action is limited to own records.

    Used by list endpoints to add an `author_id` filter (e.g. a Doctor sees only
    their own consultation records, FR-M10-18).
    """
    grants = POLICY[role].get(data_type, frozenset())
    matching = [grant for grant in grants if grant.action is action]
    return bool(matching) and all(grant.own_only for grant in matching)
