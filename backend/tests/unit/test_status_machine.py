from itertools import product

import pytest

from app.domain.enums import IdentifierStatus as Status
from app.domain.status_machine import StatusEvent, transition_status
from app.exceptions import BusinessRuleError

# The strings describe allowed destinations (U, P, H, A, D) independently of the implementation.
_STATUS_CODES = dict(zip(Status, "UPHAD", strict=True))
_EXPECTED_DESTINATIONS = {
    StatusEvent.RECOMPUTE: ("UPH", "UPH", "UPH", "A", "DPH"),
    StatusEvent.REPORT_SUBMITTED: ("UPH", "UPH", "UPH", "A", "DPH"),
    StatusEvent.REPORT_RETRACTED: ("UPH", "UPH", "UPH", "A", "DPH"),
    StatusEvent.REPORT_DECIDED: ("UPH", "UPH", "UPH", "A", "DPH"),
    StatusEvent.APPEAL_OPENED: ("", "", "A", "", ""),
    StatusEvent.APPEAL_ACCEPTED: ("", "", "", "D", ""),
    StatusEvent.APPEAL_REJECTED: ("", "", "", "UPH", ""),
    StatusEvent.APPEAL_WITHDRAWN: ("", "", "", "UPH", ""),
    StatusEvent.STAFF_LOCKED: ("H", "H", "H", "A", "DH"),
    StatusEvent.STAFF_UNLOCKED: ("UPH", "UPH", "UPH", "A", "DPH"),
}


@pytest.mark.parametrize("current,event,destination", list(product(Status, StatusEvent, Status)))
def test_every_status_event_destination_is_allowed_or_refused(
    current: Status, event: StatusEvent, destination: Status
) -> None:
    expected = dict(zip(Status, _EXPECTED_DESTINATIONS[event], strict=True))
    if _STATUS_CODES[destination] in expected[current]:
        assert transition_status(current, event, destination) is destination
    else:
        with pytest.raises(BusinessRuleError):
            transition_status(current, event, destination)
