import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from app.api.routers.auth import get_otp_sender
from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.main import create_app
from app.middleware.rate_limit import enforce_rate_limit
from app.repositories.users import UsersRepository
from app.security.jwt_tokens import issue_token
from app.security.otp_sender import OtpSender
from app.services.merchant_service import request_merchant_otp
from tests.database_setup import reset_rows

_ROOT = "/api/v1/merchants"
_FIRST = "+265000000901"
_SECOND = "+265000000902"
_REPORTER = "+265000000903"
_PROOF_PHONE = "+265000000904"
_OTHER_PROOF = "+265000000905"
_CREATE = {"slug": "synthetic-shop", "name": "Synthetic shop"}
_EMPTY_RATINGS = {"review_count": 0, "average_rating": None}


class _CaptureSender(OtpSender):
    def __init__(self) -> None:
        self.deliveries: list[tuple[str, str]] = []

    async def send(self, phone: str, code: str) -> None:
        self.deliveries.append((phone, code))


@pytest.fixture
async def merchant_api(
    database_settings: Settings,
) -> AsyncIterator[tuple[httpx.AsyncClient, Database, _CaptureSender]]:
    application = create_app(database_settings)
    sender = _CaptureSender()
    application.dependency_overrides[get_otp_sender] = lambda: sender
    # Quotas are tested separately; workflows can repeat proof requests on synthetic numbers.
    application.dependency_overrides[enforce_rate_limit] = lambda: None
    async with application.router.lifespan_context(application):
        pool = application.state.database
        async with pool.transaction() as connection:
            await reset_rows(connection)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=application), base_url="http://example.test"
        ) as client:
            yield client, pool, sender


async def _account(
    pool: Database,
    settings: Settings,
    phone: str,
    role: UserRole = UserRole.MERCHANT,
    *,
    verified: bool = True,
) -> tuple[int, dict[str, str]]:
    async with pool.transaction() as connection:
        cursor = await connection.execute(
            """
            INSERT INTO public.users (role, phone_normalized, password_hash, phone_verified_at)
            VALUES (%(role)s, %(phone)s, 'synthetic-disabled',
                    CASE WHEN %(verified)s THEN now() END)
            RETURNING id
            """,
            {"role": role, "phone": phone, "verified": verified},
        )
        (user_id,) = await cursor.fetchone()
    token = issue_token(user_id, role, "access", settings, datetime.now(UTC))
    return user_id, {"Authorization": f"Bearer {token}"}


async def _create(client: httpx.AsyncClient, headers: dict[str, str], **changes: str) -> dict:
    response = await client.post(_ROOT, headers=headers, json={**_CREATE, **changes})
    assert response.status_code == 201, response.json()
    return response.json()


async def _request(
    client: httpx.AsyncClient, headers: dict[str, str], phone: str = _PROOF_PHONE
) -> httpx.Response:
    return await client.post(
        f"{_ROOT}/me/phone/otp/request", headers=headers, json={"phone": phone}
    )


async def _verify(client: httpx.AsyncClient, headers: dict[str, str], code: str) -> httpx.Response:
    return await client.post(f"{_ROOT}/me/phone/otp/verify", headers=headers, json={"code": code})


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.headers["Cache-Control"] == "no-store"


async def test_create_read_and_update_merchant(merchant_api, database_settings: Settings) -> None:
    client, pool, _ = merchant_api
    _, headers = await _account(pool, database_settings, _FIRST)
    _error(await client.get(f"{_ROOT}/me", headers=headers), 404, "not_found")
    _error(await client.get(f"{_ROOT}/unknown-shop"), 404, "not_found")
    first = await _create(client, headers)
    assert first == {**_CREATE, "badge": "none", "verification_status": "unverified"}
    assert (await client.get(f"{_ROOT}/me", headers=headers)).json() == first
    assert (await client.get(f"{_ROOT}/synthetic-shop")).json() == {
        **_CREATE,
        "badge": "none",
        "rating_summary": _EMPTY_RATINGS,
    }
    updated = await client.patch(
        f"{_ROOT}/me", headers=headers, json={"slug": "new-shop", "description": "Synthetic goods"}
    )
    assert updated.status_code == 200
    assert updated.headers["Cache-Control"] == "no-store"
    assert updated.json() == {**first, "slug": "new-shop", "description": "Synthetic goods"}
    _error(await client.get(f"{_ROOT}/synthetic-shop"), 404, "not_found")
    assert (await client.get(f"{_ROOT}/new-shop")).json() == {
        "slug": "new-shop",
        "name": _CREATE["name"],
        "description": "Synthetic goods",
        "badge": "none",
        "rating_summary": _EMPTY_RATINGS,
    }
    _error(await client.patch(f"{_ROOT}/me", headers=headers, json={}), 422, "validation_error")


async def test_slug_collision_and_one_profile_per_owner(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, owner = await _account(pool, database_settings, _FIRST)
    _, other = await _account(pool, database_settings, _SECOND)
    created = await asyncio.gather(
        client.post(_ROOT, headers=owner, json=_CREATE),
        client.post(_ROOT, headers=other, json=_CREATE),
    )
    assert sorted(response.status_code for response in created) == [201, 409]
    lost = created[0].status_code == 409
    _error(created[0] if lost else created[1], 409, "slug_taken")
    winner, loser = (other, owner) if lost else (owner, other)
    _error(
        await client.post(_ROOT, headers=winner, json={**_CREATE, "slug": "second-shop"}),
        409,
        "conflict",
    )
    await _create(client, loser, slug="other-shop")
    _error(
        await client.patch(f"{_ROOT}/me", headers=loser, json={"slug": _CREATE["slug"]}),
        409,
        "slug_taken",
    )
    assert (await client.get(f"{_ROOT}/me", headers=loser)).json()["slug"] == "other-shop"


async def test_merchant_role_and_verified_account_required(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, reporter = await _account(pool, database_settings, _REPORTER, UserRole.REPORTER)
    _, unverified = await _account(pool, database_settings, _FIRST, verified=False)
    _error(await client.post(_ROOT, json=_CREATE), 401, "auth_invalid")
    _error(await client.post(_ROOT, headers=reporter, json=_CREATE), 403, "forbidden")
    _error(await client.post(_ROOT, headers=unverified, json=_CREATE), 403, "unverified_phone")
    for headers, status, code in [(reporter, 403, "forbidden"), ({}, 401, "auth_invalid")]:
        _error(await client.get(f"{_ROOT}/me", headers=headers), status, code)
        _error(
            await client.patch(f"{_ROOT}/me", headers=headers, json={"name": "Synthetic"}),
            status,
            code,
        )
        _error(await _request(client, headers), status, code)
        _error(await _verify(client, headers, "123456"), status, code)
    _error(await _request(client, unverified), 404, "not_found")
    _error(await _verify(client, unverified, "123456"), 404, "not_found")


async def test_merchant_proof_is_scoped_and_single_use(
    merchant_api, database_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, pool, sender = merchant_api
    codes = iter((123456, 234567, 345678, 456789))
    monkeypatch.setattr("app.services.otp_service.randbelow", lambda _: next(codes))
    first_id, owner = await _account(pool, database_settings, _FIRST)
    _, other = await _account(pool, database_settings, _SECOND)
    await _create(client, owner)
    await _create(client, other, slug="other-shop")
    _error(await _verify(client, owner, "123456"), 422, "otp_wrong")
    requested = await _request(client, owner)
    assert requested.status_code == 202
    assert requested.json() == {"status": "accepted"}
    assert sender.deliveries == [(_PROOF_PHONE, "123456")]
    assert (await _request(client, owner, _OTHER_PROOF)).status_code == 202
    _error(await _verify(client, owner, "123456"), 422, "otp_wrong")
    _error(await _verify(client, other, "234567"), 422, "otp_wrong")
    _error(
        await client.post("/api/v1/auth/otp/verify", headers=owner, json={"code": "234567"}),
        422,
        "otp_wrong",
    )
    verified = await _verify(client, owner, "234567")
    assert verified.status_code == 200
    assert verified.json() == {
        **_CREATE,
        "badge": "phone_verified",
        "phone_status": "UNKNOWN",
        "verification_status": "unverified",
    }
    _error(await _verify(client, owner, "234567"), 422, "otp_wrong")
    async with pool.connection() as connection:
        proof = await connection.execute(
            "SELECT scope, attempts, closed_reason FROM public.otp_codes ORDER BY id"
        )
        assert await proof.fetchall() == [
            ("merchant_phone", 0, "invalidated"),
            ("merchant_phone", 1, "consumed"),
        ]
        claim = await connection.execute("SELECT user_id, status FROM public.identifier_claims")
        assert await claim.fetchall() == [(first_id, "verified")]
        audit = await connection.execute(
            """
            SELECT audit.actor_id
            FROM public.audit_log AS audit
            JOIN public.identifier_claims AS claim ON claim.id = audit.target_id
            WHERE audit.target_type = 'identifier_claims'
              AND claim.user_id = %(user_id)s AND audit.action = 'insert'
            """,
            {"user_id": first_id},
        )
        assert await audit.fetchall() == [(first_id,)]


async def test_merchants_race_for_single_verified_claim(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    _, owner = await _account(pool, database_settings, _FIRST)
    _, other = await _account(pool, database_settings, _SECOND)
    await _create(client, owner)
    await _create(client, other, slug="other-shop")
    await _request(client, owner)
    await _request(client, other)
    results = await asyncio.gather(
        _verify(client, owner, sender.deliveries[0][1]),
        _verify(client, other, sender.deliveries[1][1]),
    )
    assert sorted(response.status_code for response in results) == [200, 409]
    _error(next(response for response in results if response.status_code == 409), 409, "conflict")
    async with pool.connection() as connection:
        for query in (
            "SELECT count(*) FROM public.identifier_claims WHERE status = 'verified'",
            "SELECT count(*) FROM public.merchants WHERE phone_verified_at IS NOT NULL",
        ):
            cursor = await connection.execute(query)
            assert await cursor.fetchone() == (1,)


@pytest.mark.parametrize("independent_count", [2, 3])
async def test_merchant_proof_excludes_owner_report_but_keeps_independent_warning(
    merchant_api, database_settings: Settings, independent_count: int
) -> None:
    client, pool, sender = merchant_api
    merchant_id, headers = await _account(pool, database_settings, _FIRST)
    await _create(client, headers)
    reporter_headers = [
        (await _account(pool, database_settings, f"+265000000{906 + index}", UserRole.REPORTER))[1]
        for index in range(independent_count)
    ]
    async with pool.transaction() as connection:
        await connection.execute("UPDATE public.users SET created_at = now() - interval '7 days'")
    tags = await client.get("/api/v1/tags", params={"kind": "scam"})
    report_body = {
        "identifier": {"type": "phone", "value": _PROOF_PHONE},
        "tag_ids": [tags.json()["items"][0]["id"]],
        "channel": "other",
    }
    for reporter in [headers, *reporter_headers]:
        filed = await client.post("/api/v1/reports", headers=reporter, json=report_body)
        assert filed.status_code == 201
    lookup = await client.post("/api/v1/lookup", json=report_body["identifier"])
    assert lookup.json()["status"] == "HIGH_RISK"
    assert lookup.json()["report_count"] == independent_count + 1
    await _request(client, headers)
    verified = await _verify(client, headers, sender.deliveries[-1][1])
    assert verified.status_code == 200
    expected_status = "HIGH_RISK" if independent_count == 3 else "PENDING_REVIEW"
    expected = {**_CREATE, "badge": "phone_verified", "phone_status": expected_status}
    assert verified.json() == {**expected, "verification_status": "unverified"}
    public = await client.get(f"{_ROOT}/synthetic-shop")
    expected_public = {**expected, "rating_summary": _EMPTY_RATINGS}
    assert public.json() == expected_public
    assert _PROOF_PHONE not in public.text
    lookup = await client.post("/api/v1/lookup", json=report_body["identifier"])
    assert lookup.json()["status"] == expected_status
    if independent_count == 3:
        assert lookup.json()["report_count"] == 3
    else:
        assert "report_count" not in lookup.json()
    await _request(client, headers, _OTHER_PROOF)
    _error(await _verify(client, headers, sender.deliveries[-1][1]), 409, "conflict")
    assert (await client.get(f"{_ROOT}/synthetic-shop")).json() == expected_public
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT user_id, identifiers.report_count FROM public.identifier_claims
            JOIN public.identifiers ON identifiers.id = identifier_claims.identifier_id
            WHERE identifier_claims.status = 'verified'
            """
        )
        assert await cursor.fetchall() == [(merchant_id, independent_count)]


async def test_merchant_proof_expiry_lock_and_resend(
    merchant_api, database_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, pool, sender = merchant_api
    codes = iter((123456, 234567, 345678))
    monkeypatch.setattr("app.services.otp_service.randbelow", lambda _: next(codes))
    _, headers = await _account(pool, database_settings, _FIRST)
    await _create(client, headers)
    await _request(client, headers)
    async with pool.transaction() as connection:
        await connection.execute(
            """
            UPDATE public.otp_codes SET created_at = now() - interval '2 minutes',
                expires_at = now() - interval '1 minute'
            """
        )
    _error(await _verify(client, headers, sender.deliveries[-1][1]), 422, "otp_expired")
    await _request(client, headers)
    for _ in range(4):
        _error(await _verify(client, headers, "000001"), 422, "otp_wrong")
    _error(await _verify(client, headers, "000001"), 422, "otp_locked")
    _error(await _verify(client, headers, "234567"), 422, "otp_locked")
    await _request(client, headers)
    assert (await _verify(client, headers, "345678")).status_code == 200


async def test_existing_pending_claim_verified_then_same_phone_reproof_preserves_badge(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    merchant_id, headers = await _account(pool, database_settings, _FIRST)
    await _create(client, headers)
    await _request(client, headers)
    async with pool.transaction() as connection:
        claim = await connection.execute(
            """
            INSERT INTO public.identifier_claims (identifier_id, user_id)
            SELECT id, %(user_id)s FROM public.identifiers WHERE normalized_value = %(phone)s
            RETURNING id
            """,
            {"user_id": merchant_id, "phone": _PROOF_PHONE},
        )
        (claim_id,) = await claim.fetchone()
    assert (await _verify(client, headers, sender.deliveries[-1][1])).status_code == 200
    async with pool.transaction() as connection:
        await connection.execute(
            """
            UPDATE public.merchants SET badge = 'business_verified',
                verification_status = 'verified'
            WHERE owner_id = %(owner_id)s
            """,
            {"owner_id": merchant_id},
        )
    await _request(client, headers)
    reproof = await _verify(client, headers, sender.deliveries[-1][1])
    assert reproof.status_code == 200
    assert reproof.json() == {
        **_CREATE,
        "badge": "business_verified",
        "phone_status": "UNKNOWN",
        "verification_status": "accepted",
    }
    async with pool.connection() as connection:
        claims = await connection.execute(
            "SELECT id, user_id, status FROM public.identifier_claims"
        )
        assert await claims.fetchall() == [(claim_id, merchant_id, "verified")]


async def test_disabling_delivery_invalidates_preexisting_merchant_proof(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    owner_id, headers = await _account(pool, database_settings, _FIRST)
    await _create(client, headers)
    await _request(client, headers)
    async with pool.transaction() as connection:
        await UsersRepository(connection).lock_by_id(owner_id)
        assert (
            await request_merchant_otp(
                connection, owner_id, _PROOF_PHONE, database_settings, delivery_enabled=False
            )
            is None
        )
    _error(await _verify(client, headers, sender.deliveries[-1][1]), 422, "otp_wrong")
    assert len(sender.deliveries) == 1


async def test_stale_proof_subject_cannot_create_a_verified_claim(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    _, headers = await _account(pool, database_settings, _FIRST)
    await _create(client, headers)
    await _request(client, headers)
    async with pool.transaction() as connection:
        await connection.execute(
            "DELETE FROM public.identifiers WHERE normalized_value = %(phone)s",
            {"phone": _PROOF_PHONE},
        )
    _error(await _verify(client, headers, sender.deliveries[-1][1]), 422, "otp_wrong")
    assert (await client.get(f"{_ROOT}/me", headers=headers)).json()["badge"] == "none"
