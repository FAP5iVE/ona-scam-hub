from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.main import create_app
from app.security.jwt_tokens import issue_token

_LOOKUP = "/api/v1/lookup"
_REPORTS = "/api/v1/reports"
_FEED = "/api/v1/feed/recent-flags"
_HIGH_RISK_FIELDS = {"report_count", "tags", "last_flagged_at"}


@pytest.fixture
async def client(
    seeded_database: Database, database_settings: Settings
) -> AsyncIterator[httpx.AsyncClient]:
    application = create_app(database_settings)
    application.state.database = seeded_database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application), base_url="http://example.test"
    ) as session:
        yield session


async def _authorization(pool: Database, settings: Settings, suffix: int) -> dict[str, str]:
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT id, role FROM public.users WHERE phone_normalized = %(phone)s",
            {"phone": f"+265000000{suffix}"},
        )
        account = await cursor.fetchone()
        assert account is not None
    token = issue_token(account[0], UserRole(account[1]), "access", settings, datetime.now(UTC))
    return {"Authorization": f"Bearer {token}"}


async def _report_body(client: httpx.AsyncClient, raw: str, kind: str = "website") -> dict:
    tags = await client.get("/api/v1/tags", params={"kind": "scam"})
    assert tags.status_code == 200
    return {
        "identifier": {"type": kind, "value": raw},
        "tag_ids": [tags.json()["items"][0]["id"]],
        "channel": kind if kind == "website" else "call",
    }


@pytest.mark.parametrize(
    ("suffix", "public_status"),
    [
        pytest.param(201, "UNKNOWN", id="01-unknown"),
        pytest.param(202, "PENDING_REVIEW", id="02-pending"),
        pytest.param(204, "HIGH_RISK", id="03-high-risk"),
        pytest.param(213, "UNDER_APPEAL", id="04-under-appeal"),
        pytest.param(210, "UNKNOWN", id="05-delisted-maps-to-unknown"),
    ],
)
async def test_lookup_scenarios(client: httpx.AsyncClient, suffix: int, public_status: str) -> None:
    raw = f"+265000000{suffix}"
    response = await client.post(_LOOKUP, json={"type": "phone", "value": raw})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == public_status
    assert response.headers["Cache-Control"] == "no-store"
    assert payload.keys() & _HIGH_RISK_FIELDS == (
        _HIGH_RISK_FIELDS if public_status == "HIGH_RISK" else set()
    )
    assert raw not in response.text


async def test_06_report_submission(
    client: httpx.AsyncClient, seeded_database: Database, database_settings: Settings
) -> None:
    raw = "wave-three-report.example.test"
    body = await _report_body(client, raw)
    brands = await client.get("/api/v1/brands")
    body["brand_id"] = brands.json()["items"][0]["id"]
    body["description"] = "Synthetic report context"
    headers = await _authorization(seeded_database, database_settings, 116)
    created = await client.post(_REPORTS, json=body, headers=headers)
    assert created.status_code == 201
    assert created.json()["masked_identifier"] == "***"
    assert raw not in created.text and body["description"] not in created.text
    own = await client.get(f"{_REPORTS}/mine", headers=headers)
    assert own.status_code == 200 and own.json()["items"] == [created.json()]


async def test_07_verified_owner_cannot_report(
    client: httpx.AsyncClient, seeded_database: Database, database_settings: Settings
) -> None:
    raw = "+265000000208"
    body = await _report_body(client, raw, "phone")
    headers = await _authorization(seeded_database, database_settings, 101)
    response = await client.post(_REPORTS, json=body, headers=headers)
    assert response.status_code == 403 and response.json()["error"]["code"] == "self_report"
    assert raw not in response.text


async def test_08_duplicate_report(
    client: httpx.AsyncClient, seeded_database: Database, database_settings: Settings
) -> None:
    body = await _report_body(client, "wave-three-duplicate.example.test")
    headers = await _authorization(seeded_database, database_settings, 116)
    assert (await client.post(_REPORTS, json=body, headers=headers)).status_code == 201
    duplicate = await client.post(_REPORTS, json=body, headers=headers)
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "duplicate_report"


async def test_09_daily_report_ceiling(
    client: httpx.AsyncClient, seeded_database: Database, database_settings: Settings
) -> None:
    body = await _report_body(client, "wave-three-daily.example.test")
    headers = await _authorization(seeded_database, database_settings, 111)
    response = await client.post(_REPORTS, json=body, headers=headers)
    assert response.status_code == 429 and response.json()["error"]["code"] == "daily_limit"
    assert 1 <= int(response.headers["Retry-After"]) <= 86400


async def test_10_recent_flags_are_masked(client: httpx.AsyncClient) -> None:
    response = await client.get(_FEED)
    assert response.status_code == 200
    flags = response.json()["items"]
    assert flags and all(flag["status"] == "HIGH_RISK" for flag in flags)
    assert "+265 ******04" in {flag["masked_identifier"] for flag in flags}
    assert "+265000000204" not in response.text
    assert "lookup_key" not in response.text and "identifier_id" not in response.text


async def test_11_retraction_recomputes(
    client: httpx.AsyncClient, seeded_database: Database, database_settings: Settings
) -> None:
    raw = "+265000000204"
    headers = await _authorization(seeded_database, database_settings, 112)
    async with seeded_database.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT report.id FROM public.reports AS report
            JOIN public.users AS reporter ON reporter.id = report.reporter_id
            JOIN public.identifiers AS identifier ON identifier.id = report.identifier_id
            WHERE reporter.phone_normalized = '+265000000112'
              AND identifier.normalized_value = %(phone)s AND report.status = 'open'
            """,
            {"phone": raw},
        )
        row = await cursor.fetchone()
        assert row is not None
    lookup = {"type": "phone", "value": raw}
    assert (await client.post(_LOOKUP, json=lookup)).json()["status"] == "HIGH_RISK"
    retracted = await client.post(f"{_REPORTS}/{row[0]}/retract", headers=headers)
    assert retracted.status_code == 204 and retracted.content == b""
    updated = await client.post(_LOOKUP, json=lookup)
    assert updated.json()["status"] == "PENDING_REVIEW"
    assert not updated.json().keys() & _HIGH_RISK_FIELDS


async def test_12_feed_rejects_bad_cursor(client: httpx.AsyncClient) -> None:
    response = await client.get(_FEED, params={"cursor": "not-a-cursor"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_cursor"
    assert "not-a-cursor" not in response.text
