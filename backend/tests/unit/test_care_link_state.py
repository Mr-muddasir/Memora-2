"""Exhaustive tests for the care link state machine (SRDS Fig 5.31, FR-M2-05..07)."""

from __future__ import annotations

import pytest

from app.domain.care_link_state import (
    OPEN_STATUSES,
    LinkEvent,
    LinkParty,
    next_status,
    resolve_end_event,
)
from app.domain.enums import LinkStatus
from app.domain.errors import AccessDeniedError, InvalidTransitionError

_VALID: dict[tuple[LinkStatus, LinkEvent, LinkParty], LinkStatus] = {
    (LinkStatus.PENDING, LinkEvent.ACCEPT, LinkParty.PATIENT): LinkStatus.ACTIVE,
    (LinkStatus.PENDING, LinkEvent.DECLINE, LinkParty.PATIENT): LinkStatus.DECLINED,
    (LinkStatus.PENDING, LinkEvent.CANCEL, LinkParty.MEMBER): LinkStatus.ENDED,
    (LinkStatus.ACTIVE, LinkEvent.END, LinkParty.PATIENT): LinkStatus.ENDED,
    (LinkStatus.ACTIVE, LinkEvent.END, LinkParty.MEMBER): LinkStatus.ENDED,
}

_WRONG_PARTY: set[tuple[LinkStatus, LinkEvent, LinkParty]] = {
    (LinkStatus.PENDING, LinkEvent.ACCEPT, LinkParty.MEMBER),
    (LinkStatus.PENDING, LinkEvent.DECLINE, LinkParty.MEMBER),
    (LinkStatus.PENDING, LinkEvent.CANCEL, LinkParty.PATIENT),
}

_ALL_CELLS = [
    (status, event, party) for status in LinkStatus for event in LinkEvent for party in LinkParty
]


@pytest.mark.parametrize(("status", "event", "party"), _ALL_CELLS)
def test_every_transition_cell(status: LinkStatus, event: LinkEvent, party: LinkParty) -> None:
    key = (status, event, party)
    if key in _VALID:
        assert next_status(status, event, party) is _VALID[key]
    elif key in _WRONG_PARTY:
        with pytest.raises(AccessDeniedError):
            next_status(status, event, party)
    else:
        with pytest.raises(InvalidTransitionError):
            next_status(status, event, party)


def test_open_statuses_and_resolve_end_event() -> None:
    assert frozenset({LinkStatus.PENDING, LinkStatus.ACTIVE}) == OPEN_STATUSES
    assert resolve_end_event(LinkStatus.PENDING) is LinkEvent.CANCEL
    assert resolve_end_event(LinkStatus.ACTIVE) is LinkEvent.END
    assert resolve_end_event(LinkStatus.ENDED) is LinkEvent.END
