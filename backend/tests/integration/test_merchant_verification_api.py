import asyncio

import httpx

from app.config import Settings
from app.domain.enums import UserRole
from tests.integration.test_merchant_api import (
    _account,
    _create,
    _error,
    _request,
    _verify,
)
from tests.integration.test_merchant_api import merchant_api as merchant_api

_ROOT = "/api/v1/merchants"
_MOD = "/api/v1/mod"
_KIND = {"kind": "merchant_verification"}
_NOTE = {"note": "Synthetic evidence summary"}
_TOKEN = "00000000-0000-4000-8000-000000000000"


async def _submit(client: httpx.AsyncClient, owner: dict[str, str]) -> httpx.Response:
    return await client.post(f"{_ROOT}/me/verification", headers=owner, json=_NOTE)


async def _claim(client: httpx.AsyncClient, staff: dict[str, str]) -> dict:
    response = await client.post(f"{_MOD}/queue/claim", headers=staff, json=_KIND)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    claim = response.json()
    assert claim["kind"] == "merchant_verification"
    assert claim["details"]["note"] == _NOTE["note"]
    assert set(claim["details"]) == {
        "kind",
        "merchant_slug",
        "merchant_name",
        "note",
        "submitted_at",
    }
    return claim


async def _decide(
    client: httpx.AsyncClient,
    staff: dict[str, str],
    claim: dict,
    decision: str,
) -> httpx.Response:
    return await client.post(
        f"{_MOD}/merchant-verifications/{claim['id']}/decision",
        headers=staff,
        json={
            "decision": decision,
            "note": "Synthetic staff note",
            "claim_token": claim["claim_token"],
        },
    )


async def _proof(client, sender, owner) -> None:
    assert (await _request(client, owner)).status_code == 202
    assert (await _verify(client, owner, sender.deliveries[-1][1])).status_code == 200


async def test_submission_requires_profile_and_phone_and_pending_is_exclusive(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000911")
    _, reporter = await _account(pool, database_settings, "+265000000912", UserRole.REPORTER)
    _error(await _submit(client, {}), 401, "auth_invalid")
    _error(await _submit(client, reporter), 403, "forbidden")
    _error(await _submit(client, owner), 404, "not_found")
    await _create(client, owner)
    _error(await _submit(client, owner), 403, "forbidden")
    await _proof(client, sender, owner)
    _error(
        await client.post(f"{_ROOT}/me/verification", headers=owner, json={"note": " "}),
        422,
        "validation_error",
    )
    submissions = await asyncio.gather(_submit(client, owner), _submit(client, owner))
    assert sorted(response.status_code for response in submissions) == [202, 409]
    accepted = next(response for response in submissions if response.status_code == 202)
    assert accepted.json() == {"status": "pending"}
    assert accepted.headers["Cache-Control"] == "no-store"
    _error(
        next(response for response in submissions if response.status_code == 409),
        409,
        "verification_pending",
    )
    async with pool.connection() as connection:
        cursor = await connection.execute("SELECT status, note FROM public.merchant_verifications")
        assert await cursor.fetchall() == [("pending", _NOTE["note"])]


async def test_verification_reject_retry_accept_is_atomic_and_preserves_phone_risk(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    owner_id, owner = await _account(pool, database_settings, "+265000000911")
    moderator_id, moderator = await _account(
        pool, database_settings, "+265000000912", UserRole.MODERATOR
    )
    admin_id, admin = await _account(pool, database_settings, "+265000000913", UserRole.ADMIN)
    await _create(client, owner)
    await _proof(client, sender, owner)
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.identifiers SET status = 'HIGH_RISK', report_count = 3"
        )
    assert (await _submit(client, owner)).status_code == 202
    assert (await client.get(f"{_ROOT}/me", headers=owner)).json()[
        "verification_status"
    ] == "pending"
    counts = (await client.get(f"{_MOD}/queue/counts", headers=moderator)).json()["counts"]
    assert (
        next(count["available"] for count in counts if count["kind"] == "merchant_verification")
        == 1
    )
    first = await _claim(client, moderator)
    assert first["details"]["merchant_slug"] == "synthetic-shop"
    assert (await client.post(f"{_MOD}/queue/claim", headers=admin, json=_KIND)).status_code == 204
    _error(await _decide(client, {}, first, "accept"), 401, "auth_invalid")
    _error(await _decide(client, owner, first, "accept"), 403, "forbidden")
    _error(await _decide(client, admin, first, "accept"), 409, "claim_conflict")
    _error(
        await _decide(client, moderator, {**first, "claim_token": _TOKEN}, "accept"),
        409,
        "claim_conflict",
    )
    _error(await _decide(client, moderator, {**first, "id": "999999"}, "accept"), 404, "not_found")
    assert (await _decide(client, moderator, first, "reject")).status_code == 204
    owner_profile = (await client.get(f"{_ROOT}/me", headers=owner)).json()
    assert owner_profile["badge"] == "phone_verified"
    assert owner_profile["verification_status"] == "rejected"
    assert (await _submit(client, owner)).status_code == 202
    second = await _claim(client, admin)
    assert second["id"] != first["id"]
    assert second["claim_token"] != first["claim_token"]
    _error(await _decide(client, moderator, first, "accept"), 409, "claim_conflict")
    accepted = await _decide(client, admin, second, "accept")
    assert accepted.status_code == 204
    assert accepted.headers["Cache-Control"] == "no-store"
    assert accepted.content == b""
    assert (await client.get(f"{_ROOT}/me", headers=owner)).json()[
        "verification_status"
    ] == "accepted"
    assert (await client.get(f"{_ROOT}/synthetic-shop")).json() == {
        "slug": "synthetic-shop",
        "name": "Synthetic shop",
        "badge": "business_verified",
        "phone_status": "HIGH_RISK",
        "rating_summary": {"review_count": 0, "average_rating": None},
    }
    _error(await _submit(client, owner), 403, "forbidden")
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT id, status, reviewed_by, reviewed_at IS NOT NULL, review_note, claim_token
            FROM public.merchant_verifications ORDER BY id
            """
        )
        assert await cursor.fetchall() == [
            (int(first["id"]), "rejected", moderator_id, True, "Synthetic staff note", None),
            (int(second["id"]), "accepted", admin_id, True, "Synthetic staff note", None),
        ]
        cursor = await connection.execute(
            """
            SELECT verification.id, audit.actor_id, audit.action
            FROM public.merchant_verifications AS verification
            JOIN public.audit_log AS audit
              ON audit.target_type = 'merchant_verifications' AND audit.target_id = verification.id
            ORDER BY verification.id, audit.id
            """
        )
        assert await cursor.fetchall() == [
            (int(first["id"]), owner_id, "insert"),
            (int(first["id"]), moderator_id, "update"),
            (int(first["id"]), moderator_id, "update"),
            (int(second["id"]), owner_id, "insert"),
            (int(second["id"]), admin_id, "update"),
            (int(second["id"]), admin_id, "update"),
        ]
        cursor = await connection.execute(
            """
            SELECT audit.actor_id
            FROM public.audit_log AS audit JOIN public.merchants AS merchant
              ON audit.target_type = 'merchants' AND audit.target_id = merchant.id
            WHERE merchant.owner_id = %(owner)s AND audit.action = 'update'
            ORDER BY audit.id DESC LIMIT 1
            """,
            {"owner": owner_id},
        )
        assert await cursor.fetchone() == (admin_id,)


async def test_verification_owner_promoted_to_staff_cannot_claim_or_decide_own_request(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    owner_id, owner = await _account(pool, database_settings, "+265000000911")
    _, moderator = await _account(pool, database_settings, "+265000000912", UserRole.MODERATOR)
    await _create(client, owner)
    await _proof(client, sender, owner)
    assert (await _submit(client, owner)).status_code == 202
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.users SET role = 'moderator' WHERE id = %(id)s", {"id": owner_id}
        )
    counts = (await client.get(f"{_MOD}/queue/counts", headers=owner)).json()["counts"]
    assert (
        next(count["available"] for count in counts if count["kind"] == "merchant_verification")
        == 0
    )
    assert (await client.post(f"{_MOD}/queue/claim", headers=owner, json=_KIND)).status_code == 204
    async with pool.transaction() as connection:
        cursor = await connection.execute(
            """
            UPDATE public.merchant_verifications SET claimed_by = %(actor)s, claimed_at = now(),
                claim_expires_at = now() + interval '15 minutes'
            RETURNING id, claim_token::text
            """,
            {"actor": owner_id},
        )
        verification_id, token = await cursor.fetchone()
    _error(
        await _decide(client, owner, {"id": str(verification_id), "claim_token": token}, "accept"),
        409,
        "claim_conflict",
    )
    released = await client.post(
        f"{_MOD}/queue/release",
        headers=owner,
        json={**_KIND, "id": str(verification_id), "claim_token": token},
    )
    assert released.status_code == 204
    claim = await _claim(client, moderator)
    assert (await _decide(client, moderator, claim, "accept")).status_code == 204


async def test_revoked_phone_claim_cannot_receive_business_verification(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, sender = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000911")
    _, moderator = await _account(pool, database_settings, "+265000000912", UserRole.MODERATOR)
    await _create(client, owner)
    await _proof(client, sender, owner)
    assert (await _submit(client, owner)).status_code == 202
    claim = await _claim(client, moderator)
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.identifier_claims SET status = 'revoked', revoked_at = now()"
        )
    _error(await _decide(client, moderator, claim, "accept"), 409, "claim_conflict")
    assert (await _decide(client, moderator, claim, "reject")).status_code == 204
    _error(await _submit(client, owner), 403, "forbidden")
