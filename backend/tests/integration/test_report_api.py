import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.main import create_app
from app.security.jwt_tokens import issue_token

_REPORTS = "/api/v1/reports"
_LOOKUP = "/api/v1/lookup"


@pytest.fixture
async def report_api(
    seeded_database: Database, database_settings: Settings
) -> AsyncIterator[tuple[httpx.AsyncClient, Database, Settings]]:
    app = create_app(database_settings)
    app.state.database = seeded_database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        yield client, seeded_database, database_settings


async def _actor(pool: Database, settings: Settings, suffix: int) -> dict[str, str]:
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT id, role FROM public.users WHERE phone_normalized = %(phone)s",
            {"phone": f"+265000000{suffix}"},
        )
        identifier, role = await cursor.fetchone()
    token = issue_token(identifier, UserRole(role), "access", settings, datetime.now(UTC))
    return {"Authorization": f"Bearer {token}"}


async def _body(client: httpx.AsyncClient, host: str = "new-report.example.test") -> dict:
    tags = await client.get("/api/v1/tags", params={"kind": "scam"})
    return {
        "identifier": {"type": "website", "value": host},
        "tag_ids": [tags.json()["items"][0]["id"]],
        "channel": "website",
    }


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


async def test_three_reports_raise_risk_and_retraction_drops_it(report_api) -> None:
    client, pool, settings = report_api
    body = await _body(client)
    report_ids = []
    for suffix in (116, 117, 118):
        actor = await _actor(pool, settings, suffix)
        response = await client.post(_REPORTS, json=body, headers=actor)
        assert response.status_code == 201
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json()["masked_identifier"] == "***"
        assert set(response.json()) == {"id", "status", "masked_identifier", "created_at"}
        report_ids.append(response.json()["id"])
    lookup = await client.post(_LOOKUP, json=body["identifier"])
    assert lookup.json()["status"] == "HIGH_RISK" and lookup.json()["report_count"] == 3
    assert not lookup.json()["appeal_available"]

    youth = await _actor(pool, settings, 110)
    assert (await client.post(_REPORTS, json=body, headers=youth)).status_code == 201
    assert (await client.post(_LOOKUP, json=body["identifier"])).json()["report_count"] == 3
    path = f"{_REPORTS}/{report_ids[-1]}/retract"
    _error(await client.post(path, headers=youth), 403, "forbidden")
    assert (await client.post(path, headers=actor)).status_code == 204
    _error(await client.post(path, headers=actor), 409, "conflict")
    _error(await client.post(f"{_REPORTS}/999999/retract", headers=actor), 404, "not_found")
    lookup = await client.post(_LOOKUP, json=body["identifier"])
    assert lookup.json()["status"] == "PENDING_REVIEW" and "report_count" not in lookup.json()


async def test_report_validates_references_ownership_daily_limit_and_phone_proof(
    report_api,
) -> None:
    client, pool, settings = report_api
    body = await _body(client)
    reporter = await _actor(pool, settings, 116)
    invalid_tag = {**body, "tag_ids": ["999999999"]}
    _error(await client.post(_REPORTS, json=invalid_tag, headers=reporter), 422, "validation_error")
    invalid_brand = {**body, "brand_id": "999999999"}
    _error(
        await client.post(_REPORTS, json=invalid_brand, headers=reporter), 422, "validation_error"
    )
    tags = await client.get("/api/v1/tags", params={"kind": "review"})
    review_tag = {**body, "tag_ids": [tags.json()["items"][0]["id"]]}
    _error(await client.post(_REPORTS, json=review_tag, headers=reporter), 422, "validation_error")

    own = {**body, "identifier": {"type": "phone", "value": "+265000000116"}}
    _error(await client.post(_REPORTS, json=own, headers=reporter), 403, "self_report")
    capped = await _actor(pool, settings, 111)
    limit = await client.post(_REPORTS, json=body, headers=capped)
    _error(limit, 429, "daily_limit")
    assert 1 <= int(limit.headers["Retry-After"]) <= 86400

    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.users SET phone_verified_at = NULL WHERE phone_normalized = %(phone)s",
            {"phone": "+265000000116"},
        )
    _error(await client.post(_REPORTS, json=body, headers=reporter), 403, "unverified_phone")


async def test_concurrent_submission_creates_one_report_and_owner_scoped_cursor(report_api) -> None:
    client, pool, settings = report_api
    reporter = await _actor(pool, settings, 116)
    other = await _actor(pool, settings, 117)
    body = await _body(client)
    first, second = await asyncio.gather(
        client.post(_REPORTS, json=body, headers=reporter),
        client.post(_REPORTS, json=body, headers=reporter),
    )
    assert sorted([first.status_code, second.status_code]) == [201, 409]
    _error(first if first.status_code == 409 else second, 409, "duplicate_report")

    second_body = await _body(client, "second-report.example.test")
    assert (await client.post(_REPORTS, json=second_body, headers=reporter)).status_code == 201
    result = await client.get(f"{_REPORTS}/mine", headers=reporter, params={"limit": 1})
    page = result.json()
    assert len(page["items"]) == 1 and page["next_cursor"]
    next_page = await client.get(
        f"{_REPORTS}/mine", headers=reporter, params={"limit": 1, "cursor": page["next_cursor"]}
    )
    assert next_page.json()["items"] != page["items"]
    _error(
        await client.get(f"{_REPORTS}/mine", headers=other, params={"cursor": page["next_cursor"]}),
        400,
        "invalid_cursor",
    )
