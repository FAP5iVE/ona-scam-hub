import json
from pathlib import Path

import pytest

from app.db.database import Database
from app.domain.enums import IdentifierStatus
from app.domain.status_copy import status_message
from app.domain.status_machine import StatusEvent
from app.exceptions import BusinessRuleError, NotFoundError
from app.services.status_service import recompute_status


def test_status_copy_matches_the_shared_public_wording() -> None:
    copy_path = Path(__file__).resolve().parents[3] / "shared/public-copy.json"
    messages = json.loads(copy_path.read_text(encoding="utf-8"))
    for status in IdentifierStatus:
        expected = "UNKNOWN" if status is IdentifierStatus.DELISTED else status
        assert status_message(status) == messages[expected]


async def test_status_service_reads_back_each_seed_status(seeded_database: Database) -> None:
    cases = {
        "+265000000201": "UNKNOWN",
        "+265000000202": "PENDING_REVIEW",
        "+265000000204": "HIGH_RISK",
        "+265000000210": "DELISTED",
        "+265000000213": "UNDER_APPEAL",
    }
    async with seeded_database.transaction() as connection:
        cursor = await connection.execute(
            """
            SELECT id, normalized_value FROM public.identifiers
            WHERE normalized_value = ANY(%(cases)s)
            """,
            {"cases": list(cases)},
        )
        rows = await cursor.fetchall()
        assert len(rows) == len(cases)
        for identifier_id, normalized in rows:
            identifier = await recompute_status(connection, identifier_id)
            assert identifier.status == cases[normalized]


async def test_status_service_rejects_an_unknown_identifier(database: Database) -> None:
    with pytest.raises(NotFoundError):
        async with database.transaction() as connection:
            await recompute_status(connection, -1)


async def test_appeal_acceptance_requires_a_closed_appeal_and_superseded_reports(
    seeded_database: Database,
) -> None:
    async with seeded_database.transaction() as connection:
        cursor = await connection.execute(
            "SELECT identifier_id FROM public.appeals WHERE status = 'open'"
        )
        row = await cursor.fetchone()
        assert row is not None
        identifier_id = row[0]
        with pytest.raises(BusinessRuleError):
            await recompute_status(connection, identifier_id, StatusEvent.APPEAL_ACCEPTED)
        await connection.execute(
            """
            UPDATE public.appeals SET status = 'accepted',
                reviewed_by = (SELECT min(id) FROM public.users WHERE role = 'moderator'),
                reviewed_at = now(), review_note = 'Synthetic acceptance'
            WHERE identifier_id = %(id)s AND status = 'open'
            """,
            {"id": identifier_id},
        )
        with pytest.raises(BusinessRuleError):
            await recompute_status(connection, identifier_id, StatusEvent.APPEAL_ACCEPTED)
        await connection.execute(
            """
            UPDATE public.reports SET status = 'superseded'
            WHERE identifier_id = %(id)s AND cycle = 1 AND status IN ('open', 'accepted')
            """,
            {"id": identifier_id},
        )
        identifier = await recompute_status(connection, identifier_id, StatusEvent.APPEAL_ACCEPTED)
        assert identifier.status == IdentifierStatus.DELISTED
        assert identifier.report_count == 0
        assert identifier.cycle == 1
        assert identifier.locked_by is None
        assert identifier.locked_at is None
        await connection.execute(
            """
            INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
            SELECT %(id)s, min(id), 2, 'sms' FROM public.users
            WHERE phone_normalized = '+265000000112'
            """,
            {"id": identifier_id},
        )
        identifier = await recompute_status(connection, identifier_id, StatusEvent.REPORT_SUBMITTED)
        assert identifier.status == IdentifierStatus.PENDING_REVIEW
        assert identifier.report_count == 1
        assert identifier.cycle == 2


async def test_appeal_open_event_cannot_be_used_without_an_open_appeal(
    seeded_database: Database,
) -> None:
    with pytest.raises(BusinessRuleError):
        async with seeded_database.transaction() as connection:
            cursor = await connection.execute(
                "SELECT id FROM public.identifiers WHERE normalized_value = '+265000000204'"
            )
            row = await cursor.fetchone()
            assert row is not None
            await recompute_status(connection, row[0], StatusEvent.APPEAL_OPENED)
