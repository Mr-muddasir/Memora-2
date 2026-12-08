"""Care link state machine (SRDS Fig 5.31, PRD §6).

Allowed transitions:
    pending --accept (patient)--> active
    pending --decline (patient)--> declined
    pending --cancel (member)--> ended
    active --end (patient or member)--> ended
Declined and ended are final.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from app.domain.enums import LinkStatus
from app.domain.errors import AccessDeniedError, InvalidTransitionError


class LinkEvent(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"
    CANCEL = "cancel"
    END = "end"


class LinkParty(StrEnum):
    """Which side of the link is acting."""

    PATIENT = "patient"
    MEMBER = "member"


@dataclass(frozen=True, slots=True)
class _Rule:
    target: LinkStatus
    allowed_parties: frozenset[LinkParty]


_BOTH = frozenset({LinkParty.PATIENT, LinkParty.MEMBER})

_TRANSITIONS = MappingProxyType(
    {
        (LinkStatus.PENDING, LinkEvent.ACCEPT): _Rule(
            LinkStatus.ACTIVE, frozenset({LinkParty.PATIENT})
        ),
        (LinkStatus.PENDING, LinkEvent.DECLINE): _Rule(
            LinkStatus.DECLINED, frozenset({LinkParty.PATIENT})
        ),
        (LinkStatus.PENDING, LinkEvent.CANCEL): _Rule(
            LinkStatus.ENDED, frozenset({LinkParty.MEMBER})
        ),
        (LinkStatus.ACTIVE, LinkEvent.END): _Rule(LinkStatus.ENDED, _BOTH),
    }
)

OPEN_STATUSES = frozenset({LinkStatus.PENDING, LinkStatus.ACTIVE})
"""Statuses that block a new request between the same two accounts (FR-M2-03)."""


def next_status(current: LinkStatus, event: LinkEvent, party: LinkParty) -> LinkStatus:
    """Return the status after `event`, or raise if the transition is not allowed.

    Raises:
        InvalidTransitionError: the event is not possible from `current`.
        AccessDeniedError: the event is possible but not for this party.
    """
    rule = _TRANSITIONS.get((current, event))
    if rule is None:
        raise InvalidTransitionError()
    if party not in rule.allowed_parties:
        raise AccessDeniedError()
    return rule.target


def resolve_end_event(current: LinkStatus) -> LinkEvent:
    """Map the single `/links/{id}/end` endpoint to END (active) or CANCEL (pending)."""
    return LinkEvent.CANCEL if current is LinkStatus.PENDING else LinkEvent.END
