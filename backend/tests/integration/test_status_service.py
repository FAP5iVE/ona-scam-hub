import json
from pathlib import Path

import pytest

from app.db.database import Database
from app.domain.enums import IdentifierStatus
from app.domain.status_copy import status_message
from app.exceptions import NotFoundError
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
