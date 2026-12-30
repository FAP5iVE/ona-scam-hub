import json
from pathlib import Path

import httpx

from app.config import Settings
from app.db.database import Database
from app.main import create_app

_ROOT = Path(__file__).resolve().parents[3]
_PATH = "/api/v1/lookup"


async def test_lookup_returns_seeded_contract_statuses_and_no_historical_metadata(
    seeded_database: Database, database_settings: Settings
) -> None:
    app = create_app(database_settings)
    app.state.database = seeded_database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        cases = [
            (201, "unknown"),
            (202, "pending_review"),
            (203, "pending_review"),
            (204, "high_risk"),
            (205, "high_risk"),
            (210, "unknown"),
            (213, "under_appeal"),
            (299, "unknown"),
        ]
        for suffix, name in cases:
            raw = f"+265000000{suffix}"
            response = await client.post(_PATH, json={"type": "phone", "value": raw})
            fixture = json.loads(
                (_ROOT / "contracts/fixtures/lookup" / f"{name}.json").read_text()
            )["body"]
            assert response.status_code == 200, (suffix, response.status_code)
            assert response.headers["Cache-Control"] == "no-store"
            payload = response.json()
            assert payload["status"] == fixture["status"]
            assert set(payload) == set(fixture)
            assert payload["message"] == fixture["message"]
            assert payload["links"] == fixture["links"]
            assert raw not in response.text
            if name == "high_risk":
                assert payload["report_count"] == suffix - 201
        invalid = await client.post(_PATH, json={"type": "phone", "value": "not a phone"})
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "validation_error"


async def test_lookup_releases_expired_hold_and_only_links_phone_appeals(
    seeded_database: Database, database_settings: Settings
) -> None:
    app = create_app(database_settings)
    app.state.database = seeded_database
    async with seeded_database.transaction() as connection:
        await connection.execute(
            """
            UPDATE public.reports SET created_at = now() - interval '20 minutes'
            WHERE identifier_id = (
                SELECT id FROM public.identifiers WHERE normalized_value = %(phone)s
            )
            """,
            {"phone": "+265000000207"},
        )
        await connection.execute(
            """
            UPDATE public.identifiers
            SET status = 'HIGH_RISK', last_flagged_at = now()
            WHERE normalized_value = 'case26.example.test'
            """
        )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        burst = await client.post(_PATH, json={"type": "phone", "value": "+265000000207"})
        assert burst.status_code == 200
        assert burst.json()["status"] == "HIGH_RISK" and burst.json()["report_count"] == 3
        website = await client.post(_PATH, json={"type": "website", "value": "case26.example.test"})
        assert website.json()["status"] == "HIGH_RISK"
        assert not website.json()["appeal_available"] and "appeal" not in website.json()["links"]

        async with seeded_database.transaction() as connection:
            await connection.execute(
                "UPDATE public.identifiers SET last_flagged_at = NULL "
                "WHERE normalized_value = 'case26.example.test'"
            )
        broken = await client.post(_PATH, json={"type": "website", "value": "case26.example.test"})
        assert broken.status_code == 503
        assert "case26.example.test" not in broken.text
