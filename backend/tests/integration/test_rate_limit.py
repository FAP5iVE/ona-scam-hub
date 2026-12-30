import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import APIRouter, Depends

from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.main import create_app
from app.middleware import rate_limit
from app.security.jwt_tokens import issue_token
from app.services.rate_limit_service import Quota, charge_quotas, prune_counters

_NOW = datetime(2030, 1, 1, tzinfo=UTC)


def _register_probe_routes(router: APIRouter) -> None:
    async def echo() -> dict[str, str]:
        return {"status": "ok"}

    for group, methods in (
        ("lookup", ["POST"]),
        ("report_submit", ["POST"]),
        ("merchant_write", ["POST"]),
        ("staff", ["POST", "GET"]),
        ("auth", ["POST"]),
    ):
        for method in methods:
            router.add_api_route(
                f"/probe/{group}",
                echo,
                methods=[method],
                openapi_extra={"x-rate-limit-group": group},
            )


@pytest.fixture
async def limited_api(
    database: Database, database_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[httpx.AsyncClient, list[datetime]]]:
    app = create_app(database_settings)
    router = APIRouter(dependencies=[Depends(rate_limit.enforce_rate_limit)])
    _register_probe_routes(router)
    app.include_router(router)
    moment = [_NOW]

    async def charge(database: Database, quotas: list[Quota], secret: str):
        return await charge_quotas(database, quotas, secret, observed_at=moment[0])

    monkeypatch.setattr(rate_limit, "charge_quotas", charge)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, client=("192.0.2.10", 43000)),
            base_url="http://example.test",
        ) as client,
    ):
        yield client, moment


def _assert_limit(response: httpx.Response, retry_after: int) -> None:
    assert response.status_code == 429
    assert response.headers["Retry-After"] == str(retry_after)
    assert response.headers["Cache-Control"] == "no-store"
    error = response.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["request_id"] == response.headers["X-Request-ID"]


def _trusted_peer(settings: Settings, peer: str) -> dict[str, str]:
    return {
        "X-Forwarded-For": peer,
        "X-Proxy-Auth": settings.PROXY_SHARED_SECRET.get_secret_value(),
    }


async def test_one_hundred_lookup_attempts_share_the_canonical_peer_budget(
    limited_api, caplog: pytest.LogCaptureFixture, database: Database
) -> None:
    client, moment = limited_api
    responses = await asyncio.gather(
        *(
            client.post("/probe/lookup", headers={"X-Forwarded-For": f"198.51.100.{i + 1}"})
            for i in range(100)
        )
    )
    assert sum(reply.status_code == 200 for reply in responses) == 20
    for reply in responses:
        if reply.status_code != 200:
            _assert_limit(reply, 60)
    async with database.connection() as connection:
        cursor = await connection.execute(
            "SELECT group_key, length(subject_key), count FROM public.rate_limit_counters"
        )
        assert await cursor.fetchall() == [("lookup:ip", 32, 21)]
    events = [
        record.getMessage() for record in caplog.records if record.name == rate_limit.__name__
    ]
    assert events == ["rate_limit_ip"] * 80

    assert (await client.get("/api/v1/tags")).status_code == 200
    assert (await client.get("/api/v1/health")).status_code == 200
    moment[0] += timedelta(minutes=1)
    assert (await client.post("/probe/lookup")).status_code == 200


async def test_login_charges_canonical_phone_and_outer_ip_separately(
    limited_api, database_settings: Settings
) -> None:
    client, _ = limited_api
    for phone in ["0000000123", "+265000000123", "00265000000123"] * 2:
        response = await client.post(
            "/api/v1/auth/login", json={"phone": phone, "password": "synthetic wrong password"}
        )
    _assert_limit(response, 900)

    # The rejected phone attempt already consumed an IP slot.
    for suffix in range(124, 138):
        response = await client.post(
            "/api/v1/auth/login",
            json={"phone": f"+265000000{suffix}", "password": "synthetic wrong password"},
        )
        assert response.status_code == 401
    _assert_limit(
        await client.post(
            "/api/v1/auth/login",
            json={"phone": "+265000000999", "password": "synthetic wrong password"},
        ),
        900,
    )
    reply = await client.post(
        "/api/v1/auth/login",
        json={"phone": "+265000000123", "password": "synthetic wrong password"},
        headers=_trusted_peer(database_settings, "192.0.2.11"),
    )
    assert reply.status_code == 401


async def test_otp_phone_budget_is_shared_between_trusted_peers(
    limited_api, database_settings: Settings
) -> None:
    client, _ = limited_api
    for last in range(31, 34):
        reply = await client.post(
            "/api/v1/auth/otp/request",
            json={"phone": "+265000000456"},
            headers=_trusted_peer(database_settings, f"192.0.2.{last}"),
        )
        assert reply.status_code == 202
    _assert_limit(
        await client.post(
            "/api/v1/auth/otp/request",
            json={"phone": "0000000456"},
            headers=_trusted_peer(database_settings, "192.0.2.35"),
        ),
        600,
    )


def _access(settings: Settings, account: int) -> dict[str, str]:
    token = issue_token(account, UserRole.REPORTER, "access", settings, datetime.now(UTC))
    return {"Authorization": f"Bearer {token}"}


async def test_report_budget_follows_the_verified_account_between_peers(
    limited_api, database_settings: Settings
) -> None:
    client, _ = limited_api
    auth = _access(database_settings, 71)
    for last in range(1, 11):
        headers = auth | _trusted_peer(database_settings, f"192.0.2.{last}")
        assert (await client.post("/probe/report_submit", headers=headers)).status_code == 200
    _assert_limit(await client.post("/probe/report_submit", headers=auth), 3600)
    assert (
        await client.post("/probe/report_submit", headers=_access(database_settings, 72))
    ).status_code == 200


@pytest.mark.parametrize("group", ["merchant_write", "staff", "auth"])
async def test_additional_groups_limit_actor_writes_but_not_staff_reads(
    limited_api, database_settings: Settings, group: str
) -> None:
    client, _ = limited_api
    headers = _access(database_settings, 71)
    body: dict[str, Any] | None = None
    if group == "auth":
        headers = {}
        body = {
            "refresh_token": issue_token(
                71, UserRole.REPORTER, "refresh", database_settings, datetime.now(UTC)
            )
        }
    for _ in range(20):
        reply = await client.post(f"/probe/{group}", headers=headers, json=body)
        assert reply.status_code == 200
    _assert_limit(
        await client.post(f"/probe/{group}", headers=headers, json=body),
        60,
    )
    if group == "staff":
        assert (await client.get("/probe/staff", headers=headers)).status_code == 200


async def test_quota_retries_round_up_and_cleanup_retains_live_windows(database: Database) -> None:
    instant = _NOW + timedelta(seconds=59, milliseconds=100)
    budget = [Quota("reads", "ip", "192.0.2.12", 1, 60)]
    material = "synthetic quota key"
    assert await charge_quotas(database, budget, material, observed_at=instant) is None
    limit = await charge_quotas(database, budget, material, observed_at=instant)
    assert limit is not None and limit.retry_after == 1
    assert (
        await charge_quotas(database, budget, material, observed_at=instant + timedelta(seconds=1))
        is None
    )
    assert (
        await charge_quotas(database, budget, material, observed_at=_NOW - timedelta(days=3650))
        is None
    )
    await prune_counters(database)
    async with database.connection() as connection:
        cursor = await connection.execute(
            "SELECT window_start FROM public.rate_limit_counters ORDER BY window_start"
        )
        assert await cursor.fetchall() == [(_NOW,), (_NOW + timedelta(minutes=1),)]
