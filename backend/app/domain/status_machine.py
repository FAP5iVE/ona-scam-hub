from enum import StrEnum

from app.domain.enums import IdentifierStatus as Status
from app.exceptions import BusinessRuleError


class StatusEvent(StrEnum):
    RECOMPUTE = "recompute"
    REPORT_SUBMITTED = "report_submitted"
    REPORT_RETRACTED = "report_retracted"
    REPORT_DECIDED = "report_decided"
    APPEAL_OPENED = "appeal_opened"
    APPEAL_ACCEPTED = "appeal_accepted"
    APPEAL_REJECTED = "appeal_rejected"
    APPEAL_WITHDRAWN = "appeal_withdrawn"
    STAFF_LOCKED = "staff_locked"
    STAFF_UNLOCKED = "staff_unlocked"


_ORDINARY = frozenset({Status.UNKNOWN, Status.PENDING_REVIEW, Status.HIGH_RISK})
# A policy change, or a newly eligible next-cycle report, can reopen a delisted row.
_NEW_CYCLE = frozenset({Status.DELISTED, Status.PENDING_REVIEW, Status.HIGH_RISK})
_RECOMPUTE = {
    Status.UNKNOWN: _ORDINARY,
    Status.PENDING_REVIEW: _ORDINARY,
    Status.HIGH_RISK: _ORDINARY,
    Status.UNDER_APPEAL: frozenset({Status.UNDER_APPEAL}),
    Status.DELISTED: _NEW_CYCLE,
}
_TRANSITIONS: dict[StatusEvent, dict[Status, frozenset[Status]]] = {
    StatusEvent.RECOMPUTE: _RECOMPUTE,
    StatusEvent.REPORT_SUBMITTED: _RECOMPUTE,
    StatusEvent.REPORT_RETRACTED: _RECOMPUTE,
    StatusEvent.REPORT_DECIDED: _RECOMPUTE,
    StatusEvent.APPEAL_OPENED: {Status.HIGH_RISK: frozenset({Status.UNDER_APPEAL})},
    StatusEvent.APPEAL_ACCEPTED: {Status.UNDER_APPEAL: frozenset({Status.DELISTED})},
    StatusEvent.APPEAL_REJECTED: {Status.UNDER_APPEAL: _ORDINARY},
    StatusEvent.APPEAL_WITHDRAWN: {Status.UNDER_APPEAL: _ORDINARY},
    StatusEvent.STAFF_LOCKED: {
        Status.UNKNOWN: frozenset({Status.HIGH_RISK}),
        Status.PENDING_REVIEW: frozenset({Status.HIGH_RISK}),
        Status.HIGH_RISK: frozenset({Status.HIGH_RISK}),
        Status.UNDER_APPEAL: frozenset({Status.UNDER_APPEAL}),
        Status.DELISTED: frozenset({Status.DELISTED, Status.HIGH_RISK}),
    },
    StatusEvent.STAFF_UNLOCKED: _RECOMPUTE,
}


def transition_status(current: Status, event: StatusEvent, derived: Status) -> Status:
    """Validate the SQL-derived destination without recomputing numeric policy in Python."""
    if derived not in _TRANSITIONS[event].get(current, frozenset()):
        raise BusinessRuleError()
    return derived
