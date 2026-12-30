from collections.abc import AsyncIterator

import httpx
import pytest

from app.config import Settings
from app.db.database import Database
from app.main import create_app

_FEED = "/api/v1/feed/recent-flags"
_FLAGS = [
    ("phone", "+265000000901", "+265 ******01"),
    ("email", "fixture@feed.example.test", "***@feed.example.test"),
    ("social", "instagram:fixture", "instagram:***"),
    ("website", "flagged-feed.example.test", "***"),
]


@pytest.fixture
async def feed_client(
    database: Database, database_settings: Settings
) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(database_settings)
    app.state.database = database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        yield client


async def test_feed_masks_each_type_and_uses_id_to_break_timestamp_ties(
    database: Database, feed_client: httpx.AsyncClient
) -> None:
    async with database.transaction() as connection:
        for index, (kind, value, _) in enumerate(_FLAGS):
            await connection.execute(
                """
                INSERT INTO public.identifiers
                    (type, normalized_value, lookup_key, status, report_count, last_flagged_at)
                VALUES (%(kind)s, %(value)s, %(key)s, 'HIGH_RISK', 3, transaction_timestamp())
                """,
                {"kind": kind, "value": value, "key": bytes([index]) * 32},
            )
        await connection.execute(
            """
            INSERT INTO public.identifiers (type, normalized_value, lookup_key, status)
            VALUES ('website', 'pending-feed.example.test', %(key)s, 'PENDING_REVIEW')
            """,
            {"key": bytes([len(_FLAGS)]) * 32},
        )

    first = await feed_client.get(_FEED, params={"limit": 2})
    assert first.status_code == 200 and first.headers["X-Request-ID"]
    cursor = first.json()["next_cursor"]
    assert cursor
    second = await feed_client.get(_FEED, params={"limit": 2, "cursor": cursor})
    assert second.status_code == 200 and second.json()["next_cursor"] is None
    rows = first.json()["items"] + second.json()["items"]
    assert [(row["type"], row["masked_identifier"]) for row in rows] == [
        (kind, mask) for kind, _, mask in reversed(_FLAGS)
    ]
    assert len({row["last_flagged_at"] for row in rows}) == 1
    for row in rows:
        assert row["status"] == "HIGH_RISK" and row["report_count"] == 3
        assert set(row) == {
            "type",
            "masked_identifier",
            "status",
            "report_count",
            "tags",
            "last_flagged_at",
        }
    for _, value, _ in _FLAGS:
        assert value not in first.text + second.text
    assert "pending-feed.example.test" not in first.text + second.text


async def test_feed_empty_and_input_errors(feed_client: httpx.AsyncClient) -> None:
    response = await feed_client.get(_FEED)
    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}

    invalid = await feed_client.get(_FEED, params={"cursor": "not-a-cursor"})
    assert invalid.status_code == 400
    assert invalid.json()["error"]["code"] == "invalid_cursor"
    assert invalid.headers["Cache-Control"] == "no-store"

    oversized = await feed_client.get(_FEED, params={"limit": 51})
    assert oversized.status_code == 422
    assert oversized.json()["error"]["code"] == "validation_error"
