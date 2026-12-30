import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta

import httpx
import pytest

from app.api.routers.auth import get_otp_sender
from app.config import Settings
from app.db.database import Database
from app.main import create_app
from app.security.otp_sender import OtpSender
from app.services import otp_service
from tests.database_setup import reset_rows

pytestmark = pytest.mark.usefixtures("isolated_logging")
_PHONE = "+265000000123"
_OTHER_PHONE = "+265000000124"
_AUTH = "/api/v1/auth"


class RecordingSender(OtpSender):
    def __init__(self, pool: Database) -> None:
        self.pool = pool
        self.deliveries: list[tuple[str, str]] = []

    async def send(self, phone: str, code: str) -> None:
        async with self.pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT count(*) FROM public.otp_codes WHERE closed_at IS NULL"
            )
            assert (await cursor.fetchone())[0] > 0
        self.deliveries.append((phone, code))


@pytest.fixture
async def otp_api(
    database_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[httpx.AsyncClient, Database, RecordingSender]]:
    draws = iter((120123, 120123, 120124, 120125, 120126))
    monkeypatch.setattr(otp_service, "randbelow", lambda bound: next(draws))
    app = create_app(database_settings)
    async with app.router.lifespan_context(app):
        pool = app.state.database
        async with pool.transaction() as connection:
            await reset_rows(connection)
        sender = RecordingSender(pool)
        app.dependency_overrides[get_otp_sender] = lambda: sender
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            yield client, pool, sender


async def _register(client: httpx.AsyncClient, phone: str = _PHONE) -> dict[str, str]:
    response = await client.post(
        f"{_AUTH}/register", json={"phone": phone, "password": "synthetic passphrase for proof"}
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _request(client: httpx.AsyncClient, phone: str = _PHONE) -> httpx.Response:
    return await client.post(f"{_AUTH}/otp/request", json={"phone": phone})


async def _verify(client: httpx.AsyncClient, headers: dict[str, str], code: str) -> httpx.Response:
    return await client.post(f"{_AUTH}/otp/verify", json={"code": code}, headers=headers)


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.headers["Cache-Control"] == "no-store"


async def _set_limit(pool: Database, limit: int) -> None:
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.app_settings SET value = %(limit)s WHERE key = 'otp_max_attempts'",
            {"limit": limit},
        )


async def test_request_is_uniform_and_only_committed_codes_are_delivered(otp_api) -> None:
    client, pool, sender = otp_api
    await _register(client)
    known = await _request(client, "0000000123")
    unknown = await _request(client, _OTHER_PHONE)
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json() == {"status": "accepted"}
    assert known.headers["Cache-Control"] == unknown.headers["Cache-Control"] == "no-store"
    assert sender.deliveries == [(_PHONE, "120123")]
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT scope, subject_key, code_hash, expires_at - created_at FROM public.otp_codes"
        )
        scope, subject_key, fingerprint, lifetime = await cursor.fetchone()
    assert scope == "registration"
    assert len(subject_key) == 32 and len(fingerprint) == 48
    assert b"120123" not in fingerprint
    assert lifetime == timedelta(minutes=5)
    _error(await _request(client, "malformed phone"), 422, "validation_error")


async def test_resend_invalidates_old_code_and_proof_is_consumed_once(otp_api) -> None:
    client, pool, sender = otp_api
    headers = await _register(client)
    _error(await _verify(client, headers, "120123"), 422, "otp_wrong")
    await _request(client)
    await _request(client)
    assert sender.deliveries == [(_PHONE, "120123"), (_PHONE, "120124")]
    _error(await _verify(client, headers, "120123"), 422, "otp_wrong")
    accepted = await _verify(client, headers, "120124")
    assert accepted.status_code == 200
    assert accepted.json() == {
        "id": accepted.json()["id"],
        "role": "reporter",
        "phone_verified": True,
    }
    assert accepted.headers["Cache-Control"] == "no-store"
    _error(await _verify(client, headers, "120124"), 422, "otp_wrong")
    await _request(client)
    assert len(sender.deliveries) == 2
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT closed_reason, attempts FROM public.otp_codes ORDER BY id"
        )
        assert await cursor.fetchall() == [("invalidated", 0), ("consumed", 1)]


async def test_wrong_attempts_commit_and_lock_at_current_limit(otp_api) -> None:
    client, pool, _ = otp_api
    headers = await _register(client)
    await _request(client)
    try:
        await _set_limit(pool, 2)
        _error(await _verify(client, headers, "000001"), 422, "otp_wrong")
        _error(await _verify(client, headers, "000002"), 422, "otp_locked")
        _error(await _verify(client, headers, "120123"), 422, "otp_locked")
        async with pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT attempts, closed_reason FROM public.otp_codes"
            )
            assert await cursor.fetchone() == (2, "locked")
    finally:
        await _set_limit(pool, 5)


async def test_lowered_limit_locks_an_existing_proof(otp_api) -> None:
    client, pool, _ = otp_api
    headers = await _register(client)
    await _request(client)
    try:
        _error(await _verify(client, headers, "000001"), 422, "otp_wrong")
        await _set_limit(pool, 1)
        _error(await _verify(client, headers, "120123"), 422, "otp_locked")
    finally:
        await _set_limit(pool, 5)


async def test_expiry_is_retained_and_code_is_bound_to_current_account(otp_api) -> None:
    client, pool, _ = otp_api
    first = await _register(client)
    second = await _register(client, _OTHER_PHONE)
    await _request(client)
    _error(await _verify(client, second, "120123"), 422, "otp_wrong")
    async with pool.transaction() as connection:
        await connection.execute(
            """
            UPDATE public.otp_codes SET created_at = now() - interval '2 seconds',
                                        expires_at = now() - interval '1 second'
            """
        )
    _error(await _verify(client, first, "120123"), 422, "otp_expired")
    _error(await _verify(client, first, "120123"), 422, "otp_expired")


async def test_racing_verification_consumes_one_proof(otp_api) -> None:
    client, _, _ = otp_api
    headers = await _register(client)
    await _request(client)
    results = await asyncio.gather(
        _verify(client, headers, "120123"), _verify(client, headers, "120123")
    )
    assert sorted(result.status_code for result in results) == [200, 422]


async def test_authorization_and_account_state_restrict_registration_proof(otp_api) -> None:
    client, pool, sender = otp_api
    headers = await _register(client)
    _error(await _verify(client, {}, "120123"), 401, "auth_invalid")
    _error(await _verify(client, headers, "wrong shape"), 422, "validation_error")
    async with pool.transaction() as connection:
        await connection.execute("UPDATE public.users SET role = 'moderator'")
    _error(await _verify(client, headers, "120123"), 403, "forbidden")
    async with pool.transaction() as connection:
        await connection.execute("UPDATE public.users SET is_active = false")
    assert (await _request(client)).status_code == 202
    assert sender.deliveries == []


async def test_new_account_can_report_after_phone_verification(otp_api) -> None:
    client, _, sender = otp_api
    headers = await _register(client)
    tags = await client.get("/api/v1/tags", params={"kind": "scam"})
    assert tags.status_code == 200
    payload = {
        "identifier": {"type": "website", "value": "hosted-smoke.example.test"},
        "tag_ids": [tags.json()["items"][0]["id"]],
        "channel": "website",
    }
    _error(
        await client.post("/api/v1/reports", json=payload, headers=headers),
        403,
        "unverified_phone",
    )
    assert (await _request(client)).status_code == 202
    verified = await _verify(client, headers, sender.deliveries[-1][1])
    assert verified.status_code == 200
    assert verified.json()["phone_verified"] is True
    report = await client.post("/api/v1/reports", json=payload, headers=headers)
    assert report.status_code == 201
    assert report.json()["masked_identifier"] == "***"
    listed = await client.get("/api/v1/reports/mine", headers=headers)
    assert listed.status_code == 200
    (entry,) = listed.json()["items"]
    assert entry == report.json()
