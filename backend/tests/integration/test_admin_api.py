import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.domain.enums import UserRole
from app.main import create_app
from app.middleware import rate_limit
from app.security.jwt_tokens import issue_token
from app.services.rate_limit_service import Quota, charge_quotas

pytestmark = pytest.mark.usefixtures("isolated_logging")
_PREFIX = "/api/v1"
_AUDIT = f"{_PREFIX}/admin/audit"


@pytest.fixture
async def api(
    database: Database, database_settings: Settings
) -> AsyncIterator[tuple[FastAPI, httpx.AsyncClient]]:
    app = create_app(database_settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("192.0.2.61", 43000)),
            base_url="http://example.test",
        ) as client,
    ):
        yield app, client


async def _user(database: Database, role: UserRole, suffix: int, *, active: bool = True) -> int:
    async with database.transaction() as connection:
        cursor = await connection.execute(
            """
            INSERT INTO public.users (role, phone_normalized, password_hash, is_active)
            VALUES (%(role)s, %(phone)s, %(password)s, %(active)s) RETURNING id
            """,
            {
                "role": role,
                "phone": f"+265000000{suffix:03d}",
                "password": "synthetic encoded credential",
                "active": active,
            },
        )
        row = await cursor.fetchone()
        assert row is not None
        return int(row[0])


def _credentials(settings: Settings, account_id: int, role: UserRole) -> dict[str, str]:
    token = issue_token(account_id, role, "access", settings, datetime.now(UTC))
    return {"Authorization": f"Bearer {token}"}


def _role_path(account_id: int) -> str:
    return f"{_PREFIX}/admin/users/{account_id}/role"


async def test_analytics_returns_seven_utc_buckets_and_raw_counts(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    admin = await _user(database, UserRole.ADMIN, 680)
    reporter = await _user(database, UserRole.REPORTER, 681)
    async with database.transaction() as connection:
        rows = await connection.execute(
            """
            INSERT INTO public.identifiers (type, normalized_value, lookup_key, status,
                 last_flagged_at)
            VALUES ('website', 'analytics.example.test', digest('test-analytics', 'sha256'),
                    'HIGH_RISK', statement_timestamp() - interval '2 days')
            RETURNING id, (last_flagged_at AT TIME ZONE 'UTC')::date
            """
        )
        identifier, day = await rows.fetchone()
        await connection.execute(
            """
            INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
            VALUES (%s, %s, 1, 'website', statement_timestamp() - interval '2 days')
            """,
            (identifier, reporter),
        )
        counts = await (
            await connection.execute(
                """
                SELECT (SELECT count(*) FROM public.reports),
                    (SELECT count(*) FROM public.identifiers WHERE status='HIGH_RISK'),
                    (SELECT count(*) FROM public.appeals WHERE status='open'),
                    (SELECT count(*) FROM public.merchants)
                """
            )
        ).fetchone()
    path = f"{_PREFIX}/admin/analytics/summary"
    assert (
        await client.get(path, headers=_credentials(database_settings, reporter, UserRole.REPORTER))
    ).status_code == 403
    result = await client.get(path, headers=_credentials(database_settings, admin, UserRole.ADMIN))
    assert result.status_code == 200
    assert result.headers["Cache-Control"] == "no-store"
    summary = result.json()
    assert (
        tuple(summary[name] for name in ("reports", "high_risk", "open_appeals", "merchants"))
        == counts
    )
    days = summary["trend"]
    assert len(days) == 7
    dates = [date.fromisoformat(item["date"]) for item in days]
    assert dates == [dates[0] + timedelta(days=offset) for offset in range(7)]
    assert next(item for item in days if item["date"] == str(day)) == {
        "date": str(day),
        "reports": 1,
        "high_risk": 1,
    }
    assert sum(item["reports"] for item in days) == sum(item["high_risk"] for item in days) == 1


async def test_role_change_updates_current_permissions_and_appends_actor_audit(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    admin_id = await _user(database, UserRole.ADMIN, 610)
    reporter_id = await _user(database, UserRole.REPORTER, 611)
    admin_header = _credentials(database_settings, admin_id, UserRole.ADMIN)
    reporter_header = _credentials(database_settings, reporter_id, UserRole.REPORTER)

    assert (await client.get(_AUDIT)).status_code == 401
    assert (await client.post(_role_path(reporter_id), json={"role": "admin"})).status_code == 401
    assert (await client.get(_AUDIT, headers=reporter_header)).status_code == 403
    assert (
        await client.post(_role_path(admin_id), headers=reporter_header, json={"role": "reporter"})
    ).status_code == 403
    response = await client.post(
        _role_path(reporter_id), headers=admin_header, json={"role": "admin"}
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {"id": str(reporter_id), "role": "admin", "phone_verified": False}
    listing = await client.get(
        _AUDIT,
        headers=reporter_header,
        params={"action": "update", "target_type": "users", "actor_id": str(admin_id)},
    )
    assert listing.status_code == 200
    events = listing.json()["items"]
    assert len(events) == 1
    assert events[0]["target_id"] == str(reporter_id)
    assert events[0]["actor_id"] == str(admin_id)
    assert events[0]["request_id"] == response.headers["X-Request-ID"]
    assert set(events[0]) == {
        "id",
        "actor_id",
        "action",
        "target_type",
        "target_id",
        "occurred_at",
        "request_id",
    }

    demotion = await client.post(
        _role_path(reporter_id), headers=admin_header, json={"role": "reporter"}
    )
    assert demotion.status_code == 200
    denied = await client.get(_AUDIT, headers=reporter_header)
    assert denied.status_code == 403


async def test_last_active_admin_cannot_be_removed_and_invalid_requests_are_safe(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    admin_id = await _user(database, UserRole.ADMIN, 612)
    await _user(database, UserRole.ADMIN, 613, active=False)
    deleted_id = await _user(database, UserRole.REPORTER, 624)
    async with database.transaction() as connection:
        await connection.execute(
            """
            UPDATE public.users SET is_active = false, deleted_at = now(),
                phone_normalized = NULL, password_hash = NULL
            WHERE id = %(id)s
            """,
            {"id": deleted_id},
        )
    headers = _credentials(database_settings, admin_id, UserRole.ADMIN)
    invalid = [
        (_role_path(admin_id), {"role": "owner"}, 422, "validation_error"),
        (_role_path(admin_id), {"role": "reporter", "note": "ignored"}, 422, "validation_error"),
        (_role_path(0), {"role": "reporter"}, 422, "validation_error"),
        (_role_path(2**63 - 1), {"role": "reporter"}, 404, "not_found"),
        (_role_path(deleted_id), {"role": "admin"}, 404, "not_found"),
        (_role_path(admin_id), {"role": "reporter"}, 409, "conflict"),
    ]
    for path, payload, status, code in invalid:
        response = await client.post(path, headers=headers, json=payload)
        assert response.status_code == status
        assert response.json()["error"]["code"] == code
        assert response.headers["Cache-Control"] == "no-store"

    unchanged = await client.post(_role_path(admin_id), headers=headers, json={"role": "admin"})
    assert unchanged.status_code == 200
    rows = await client.get(
        _AUDIT, headers=headers, params={"actor_id": str(admin_id), "action": "update"}
    )
    assert rows.json() == {"items": [], "next_cursor": None}


async def test_simultaneous_self_demotions_preserve_one_active_admin(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    first = await _user(database, UserRole.ADMIN, 614)
    second = await _user(database, UserRole.ADMIN, 615)
    responses = await asyncio.gather(
        client.post(
            _role_path(first),
            headers=_credentials(database_settings, first, UserRole.ADMIN),
            json={"role": "moderator"},
        ),
        client.post(
            _role_path(second),
            headers=_credentials(database_settings, second, UserRole.ADMIN),
            json={"role": "moderator"},
        ),
    )
    assert sorted(response.status_code for response in responses) == [200, 409]
    async with database.connection() as connection:
        cursor = await connection.execute(
            "SELECT count(*) FROM public.users WHERE role = 'admin' AND is_active"
        )
        assert await cursor.fetchone() == (1,)


async def test_concurrent_cross_demotions_never_authorize_a_demoted_actor(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    first = await _user(database, UserRole.ADMIN, 616)
    second = await _user(database, UserRole.ADMIN, 617)
    responses = await asyncio.gather(
        client.post(
            _role_path(second),
            headers=_credentials(database_settings, first, UserRole.ADMIN),
            json={"role": "moderator"},
        ),
        client.post(
            _role_path(first),
            headers=_credentials(database_settings, second, UserRole.ADMIN),
            json={"role": "moderator"},
        ),
    )
    assert sorted(response.status_code for response in responses) == [200, 403]


async def test_audit_filter_and_opaque_cursor_match_sort_with_timestamp_ties(
    api, database: Database, database_settings: Settings
) -> None:
    _, client = api
    admin_id = await _user(database, UserRole.ADMIN, 618)
    headers = _credentials(database_settings, admin_id, UserRole.ADMIN)
    async with database.transaction() as connection:
        await set_session_context(connection, actor_id=admin_id, request_id="synthetic-ba06-audit")
        await connection.execute(
            """
            INSERT INTO public.users (phone_normalized, password_hash)
            VALUES (%(one)s, 'synthetic audit fixture'),
                   (%(two)s, 'synthetic audit fixture'),
                   (%(three)s, 'synthetic audit fixture')
            """,
            {
                "one": "+265000000619",
                "two": "+265000000620",
                "three": "+265000000621",
            },
        )
        await connection.execute(
            "UPDATE public.users SET is_active = false WHERE phone_normalized = %(phone)s",
            {"phone": "+265000000619"},
        )
    filters = {"action": "insert", "target_type": "users", "actor_id": str(admin_id)}
    full = await client.get(_AUDIT, headers=headers, params=filters)
    all_events = full.json()["items"]
    assert len(all_events) == 3
    assert len({event["occurred_at"] for event in all_events}) == 1
    assert [int(event["id"]) for event in all_events] == sorted(
        (int(event["id"]) for event in all_events), reverse=True
    )

    first = await client.get(_AUDIT, headers=headers, params=filters | {"limit": 2})
    assert first.status_code == 200 and first.headers["Cache-Control"] == "no-store"
    cursor = first.json()["next_cursor"]
    assert first.json()["items"] == all_events[:2] and cursor
    second = await client.get(
        _AUDIT, headers=headers, params=filters | {"cursor": cursor, "limit": 2}
    )
    assert second.json() == {"items": all_events[2:], "next_cursor": None}

    for overrides in (
        {"action": "update"},
        {"target_type": "reports"},
        {"actor_id": str(admin_id + 1)},
    ):
        invalid = await client.get(
            _AUDIT, headers=headers, params=filters | overrides | {"cursor": cursor}
        )
        assert invalid.status_code == 400 and invalid.json()["error"]["code"] == "invalid_cursor"
    invalid = await client.get(_AUDIT, headers=headers, params={"cursor": "not-a-verified-cursor"})
    assert invalid.status_code == 400
    for invalid_query in ({"actor_id": "0"}, {"limit": 51}):
        invalid = await client.get(_AUDIT, headers=headers, params=invalid_query)
        assert invalid.status_code == 422
    empty = await client.get(_AUDIT, headers=headers, params=filters | {"target_type": "appeals"})
    assert empty.json() == {"items": [], "next_cursor": None}


async def test_real_admin_routes_share_ip_budget_and_actor_write_limit(
    api, database: Database, database_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, client = api
    admin_id = await _user(database, UserRole.ADMIN, 622)
    target = await _user(database, UserRole.REPORTER, 623)
    headers = _credentials(database_settings, admin_id, UserRole.ADMIN)

    async def charge(pool: Database, quotas: list[Quota], secret: str):
        return await charge_quotas(
            pool, quotas, secret, observed_at=datetime(2030, 1, 1, tzinfo=UTC)
        )

    monkeypatch.setattr(rate_limit, "charge_quotas", charge)
    for _ in range(20):
        response = await client.post(_role_path(target), headers=headers, json={"role": "reporter"})
        assert response.status_code == 200
    exhausted = await client.post(_role_path(target), headers=headers, json={"role": "merchant"})
    assert exhausted.status_code == 429
    assert exhausted.headers["Retry-After"] == "60"
    assert exhausted.json()["error"]["code"] == "rate_limited"

    for _ in range(99):
        assert (await client.get(_AUDIT, headers=headers)).status_code == 200
    exhausted = await client.get(_AUDIT, headers=headers)
    assert exhausted.status_code == 429
    assert exhausted.headers["Retry-After"] == "60"
