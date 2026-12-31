import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest

from app.api.routers.auth import get_otp_sender
from app.config import Settings
from app.db.database import Database
from app.domain.enums import IdentifierStatus, UserRole
from app.domain.status_copy import status_message
from app.exceptions import ConflictError
from app.main import create_app
from app.middleware.rate_limit import enforce_rate_limit
from app.repositories.appeals import AppealsRepository
from app.security.jwt_tokens import issue_token
from app.security.otp_sender import OtpSender

_ROOT = "/api/v1"
_TARGET = "+265000000205"
_REASON = "Synthetic appeal reason"
_TOKEN = "00000000-0000-4000-8000-000000000000"


class _CaptureSender(OtpSender):
    def __init__(self) -> None:
        self.deliveries: list[tuple[str, str]] = []

    async def send(self, phone: str, code: str) -> None:
        self.deliveries.append((phone, code))


@pytest.fixture
async def appeal_api(
    seeded_database: Database,
    database_settings: Settings,
) -> AsyncIterator[tuple[httpx.AsyncClient, Database, Settings, _CaptureSender]]:
    app = create_app(database_settings)
    app.state.database = seeded_database
    sender = _CaptureSender()
    app.dependency_overrides[get_otp_sender] = lambda: sender
    app.dependency_overrides[enforce_rate_limit] = lambda: None
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        yield client, seeded_database, database_settings, sender


async def _actor(pool: Database, settings: Settings, suffix: int) -> tuple[int, dict[str, str]]:
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT id, role FROM public.users WHERE phone_normalized = %(phone)s",
            {"phone": f"+265000000{suffix}"},
        )
        row = await cursor.fetchone()
        assert row is not None
        actor_id, role = row
    token = issue_token(actor_id, UserRole(role), "access", settings, datetime.now(UTC))
    return actor_id, {"Authorization": f"Bearer {token}"}


def _subject(phone: str = _TARGET) -> dict[str, str]:
    return {"type": "phone", "value": phone}


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.json()
    assert response.json()["error"]["code"] == code
    assert response.headers["Cache-Control"] == "no-store"


async def _start(client: httpx.AsyncClient, headers: dict[str, str], phone: str = _TARGET):
    return await client.post(
        f"{_ROOT}/appeals/start", headers=headers, json={"identifier": _subject(phone)}
    )


async def _create(
    client: httpx.AsyncClient, headers: dict[str, str], code: str, phone: str = _TARGET
):
    return await client.post(
        f"{_ROOT}/appeals",
        headers=headers,
        json={"identifier": _subject(phone), "code": code, "reason": _REASON},
    )


async def _open(
    client: httpx.AsyncClient, headers: dict[str, str], sender: _CaptureSender, phone: str = _TARGET
):
    response = await _start(client, headers, phone)
    assert response.status_code == 202
    assert response.json() == {"status": "accepted"}
    assert response.headers["Cache-Control"] == "no-store"
    delivered_phone, code = sender.deliveries[-1]
    assert delivered_phone == phone
    created = await _create(client, headers, code, phone)
    assert created.status_code == 201, created.json()
    assert set(created.json()) == {"id", "status", "masked_identifier", "created_at"}
    assert created.json()["status"] == "open"
    assert phone not in created.text and _REASON not in created.text
    assert created.headers["Cache-Control"] == "no-store"
    return created


async def _claim(client: httpx.AsyncClient, headers: dict[str, str], appeal_id: str) -> dict:
    # The seeded queue includes an older appeal, so take that first when present.
    for _ in range(2):
        response = await client.post(
            f"{_ROOT}/mod/queue/claim", headers=headers, json={"kind": "appeal"}
        )
        assert response.status_code == 200, response.text
        body = response.json()
        if body["id"] == appeal_id:
            assert body["details"]["kind"] == "appeal"
            assert body["details"]["reason"] == _REASON
            return body
    raise AssertionError("The new appeal was not claimable")


async def _lookup(
    client: httpx.AsyncClient, status: IdentifierStatus, phone: str = _TARGET
) -> None:
    response = await client.post(f"{_ROOT}/lookup", json=_subject(phone))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == status
    assert data["message"] == status_message(status)
    assert data["appeal_available"] == (status == IdentifierStatus.HIGH_RISK)
    assert phone not in response.text
    if status != IdentifierStatus.HIGH_RISK:
        assert not {"report_count", "tags", "last_flagged_at"} & data.keys()


async def _audit(pool: Database, response: httpx.Response, actor: int, expected: set[str]) -> None:
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT target_type FROM public.audit_log WHERE request_id = %(request)s "
            "AND actor_id = %(actor)s",
            {"request": response.headers["X-Request-ID"], "actor": actor},
        )
        assert expected <= {row[0] for row in await cursor.fetchall()}


async def test_acceptance_delists_and_new_report_starts_fresh_cycle(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    claimant, headers = await _actor(pool, settings, 116)
    moderator, staff = await _actor(pool, settings, 127)
    _, second_staff = await _actor(pool, settings, 128)
    _, new_reporter = await _actor(pool, settings, 117)
    await _lookup(client, IdentifierStatus.HIGH_RISK)
    created = await _open(client, headers, sender)
    await _audit(pool, created, claimant, {"appeals", "identifier_claims", "identifiers"})
    appeal_id = created.json()["id"]
    await _lookup(client, IdentifierStatus.UNDER_APPEAL)
    _error(await _start(client, headers), 409, "appeal_open")
    _error(await _create(client, headers, "000000"), 409, "appeal_open")
    claim = await _claim(client, staff, appeal_id)
    path = f"{_ROOT}/mod/appeals/{appeal_id}/decision"
    decision = {
        "decision": "accept",
        "note": "Synthetic accepted",
        "claim_token": claim["claim_token"],
    }
    _error(await client.post(path, headers=second_staff, json=decision), 409, "claim_conflict")
    decided = await client.post(path, headers=staff, json=decision)
    assert decided.status_code == 204
    await _audit(pool, decided, moderator, {"appeals", "reports", "identifiers"})
    _error(await client.post(path, headers=staff, json=decision), 409, "claim_conflict")
    await _lookup(client, IdentifierStatus.UNKNOWN)
    mine = await client.get(f"{_ROOT}/appeals/mine", headers=headers)
    assert mine.json()["items"][0]["status"] == "accepted"
    assert _TARGET not in mine.text and _REASON not in mine.text
    tags = (await client.get(f"{_ROOT}/tags", params={"kind": "scam"})).json()["items"]
    submitted = await client.post(
        f"{_ROOT}/reports",
        headers=new_reporter,
        json={
            "identifier": _subject(),
            "channel": "call",
            "tag_ids": [tags[0]["id"]],
        },
    )
    assert submitted.status_code == 201
    await _lookup(client, IdentifierStatus.PENDING_REVIEW)
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """SELECT identifier.cycle, report.cycle, report.status
               FROM public.identifiers AS identifier
               JOIN public.reports AS report ON report.identifier_id = identifier.id
               WHERE identifier.normalized_value = %(phone)s ORDER BY report.cycle, report.id""",
            {"phone": _TARGET},
        )
        assert await cursor.fetchall() == [(2, 1, "superseded")] * 4 + [(2, 2, "open")]


async def test_rejection_cooldown_and_owner_scoped_withdrawal(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    claimant, headers = await _actor(pool, settings, 116)
    _, stranger = await _actor(pool, settings, 117)
    moderator, staff = await _actor(pool, settings, 127)
    created = await _open(client, headers, sender)
    appeal_id = created.json()["id"]
    withdraw_path = f"{_ROOT}/appeals/{appeal_id}/withdraw"
    _error(await client.post(withdraw_path, headers=stranger), 403, "forbidden")
    claim = await _claim(client, staff, appeal_id)
    rejected = await client.post(
        f"{_ROOT}/mod/appeals/{appeal_id}/decision",
        headers=staff,
        json={
            "decision": "reject",
            "note": "Synthetic rejected",
            "claim_token": claim["claim_token"],
        },
    )
    assert rejected.status_code == 204
    await _audit(pool, rejected, moderator, {"appeals", "identifiers"})
    await _lookup(client, IdentifierStatus.HIGH_RISK)
    _error(await _start(client, headers), 409, "appeal_cooldown")
    _error(await _create(client, headers, "000000"), 409, "appeal_cooldown")
    _error(await client.post(withdraw_path, headers=headers), 409, "conflict")
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.appeals SET reviewed_at = now() - interval '8 days' WHERE id = %(id)s",
            {"id": int(appeal_id)},
        )
    new_appeal = await _open(client, headers, sender)
    new_id = new_appeal.json()["id"]
    claim = await _claim(client, staff, new_id)
    withdrawn = await client.post(f"{_ROOT}/appeals/{new_id}/withdraw", headers=headers)
    assert withdrawn.status_code == 204
    await _audit(pool, withdrawn, claimant, {"appeals", "identifiers"})
    await _lookup(client, IdentifierStatus.HIGH_RISK)
    _error(
        await client.post(
            f"{_ROOT}/mod/appeals/{new_id}/decision",
            headers=staff,
            json={
                "decision": "accept",
                "note": "Synthetic stale",
                "claim_token": claim["claim_token"],
            },
        ),
        409,
        "claim_conflict",
    )
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT claimed_by, claimed_at, claim_expires_at, claim_token FROM public.appeals "
            "WHERE id = %(id)s",
            {"id": int(new_id)},
        )
        assert await cursor.fetchone() == (None, None, None, None)
    page = (await client.get(f"{_ROOT}/appeals/mine", headers=headers, params={"limit": 1})).json()
    assert page["items"][0]["status"] == "withdrawn" and page["next_cursor"]
    query = {"limit": 1, "cursor": page["next_cursor"]}
    older = await client.get(f"{_ROOT}/appeals/mine", headers=headers, params=query)
    assert older.json()["items"][0]["status"] == "rejected" and older.json()["next_cursor"] is None
    _error(
        await client.get(f"{_ROOT}/appeals/mine", headers=stranger, params=query),
        400,
        "invalid_cursor",
    )
    assert (await client.get(f"{_ROOT}/appeals/mine", headers=stranger)).json()["items"] == []


async def test_otp_is_bound_to_claimant_and_subject_and_failures_persist(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    claimant, headers = await _actor(pool, settings, 116)
    _, wrong_claimant = await _actor(pool, settings, 117)
    _, staff = await _actor(pool, settings, 127)
    _error(await _start(client, staff), 403, "forbidden")
    _error(await _start(client, headers, "+265000000201"), 404, "not_listed")
    _error(
        await client.post(
            f"{_ROOT}/appeals/start",
            headers=headers,
            json={
                "identifier": {"type": "email", "value": "case024@example.test"},
            },
        ),
        404,
        "not_listed",
    )
    _error(await _create(client, headers, "000000"), 422, "otp_wrong")
    assert (await _start(client, headers)).status_code == 202
    code = sender.deliveries[-1][1]
    _error(await _create(client, wrong_claimant, code), 422, "otp_wrong")
    _error(await _create(client, headers, code, "+265000000204"), 422, "otp_wrong")
    wrong_code = "000000" if code != "000000" else "000001"
    for _ in range(4):
        _error(await _create(client, headers, wrong_code), 422, "otp_wrong")
    _error(await _create(client, headers, wrong_code), 422, "otp_locked")
    _error(await _create(client, headers, code), 422, "otp_locked")
    assert (await _start(client, headers)).status_code == 202
    code = sender.deliveries[-1][1]
    async with pool.transaction() as connection:
        await connection.execute(
            """UPDATE public.otp_codes SET created_at = now() - interval '10 minutes',
               expires_at = now() - interval '5 minutes'
               WHERE user_id = %(id)s AND scope = 'appeal' AND closed_at IS NULL""",
            {"id": claimant},
        )
    _error(await _create(client, headers, code), 422, "otp_expired")
    _error(await _create(client, headers, code), 422, "otp_expired")
    assert (await _open(client, headers, sender)).status_code == 201


async def test_existing_verified_owner_cannot_be_displaced(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    owner, legitimate_headers = await _actor(pool, settings, 106)
    _, stranger = await _actor(pool, settings, 116)
    phone = "+265000000204"
    assert (await _start(client, stranger, phone)).status_code == 202
    _error(await _create(client, stranger, sender.deliveries[-1][1], phone), 403, "forbidden")
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """SELECT claim.user_id FROM public.identifier_claims AS claim
               JOIN public.identifiers AS identifier ON identifier.id = claim.identifier_id
               WHERE identifier.normalized_value = %(phone)s AND claim.status = 'verified'""",
            {"phone": phone},
        )
        assert await cursor.fetchall() == [(owner,)]
    assert (await _open(client, legitimate_headers, sender, phone)).status_code == 201


async def test_not_found_and_stale_appeal_decisions(appeal_api) -> None:
    client, pool, settings, _ = appeal_api
    _, claimant = await _actor(pool, settings, 116)
    _, staff = await _actor(pool, settings, 127)
    _error(
        await client.post(f"{_ROOT}/appeals/99999999/withdraw", headers=claimant), 404, "not_found"
    )
    _error(
        await client.post(
            f"{_ROOT}/mod/appeals/99999999/decision",
            headers=staff,
            json={"decision": "accept", "note": "Synthetic decision", "claim_token": _TOKEN},
        ),
        404,
        "not_found",
    )


async def test_disabled_otp_sender_invalidates_existing_proof(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    _, headers = await _actor(pool, settings, 116)
    assert (await _start(client, headers)).status_code == 202
    code = sender.deliveries[-1][1]
    disabled = create_app(settings)
    disabled.state.database = pool
    disabled.dependency_overrides[get_otp_sender] = lambda: None
    disabled.dependency_overrides[enforce_rate_limit] = lambda: None
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=disabled),
        base_url="http://example.test",
    ) as unavailable_sender:
        assert (await _start(unavailable_sender, headers)).status_code == 202
        assert (await _start(unavailable_sender, headers)).status_code == 202
        _error(await _create(unavailable_sender, headers, code), 422, "otp_wrong")
    _error(await _start(client, headers, "+265000000299"), 404, "not_listed")


async def test_two_claimants_proving_the_same_phone_can_open_only_one_appeal(appeal_api) -> None:
    client, pool, settings, sender = appeal_api
    _, first = await _actor(pool, settings, 116)
    _, second = await _actor(pool, settings, 117)
    assert (await _start(client, first)).status_code == 202
    first_code = sender.deliveries[-1][1]
    assert (await _start(client, second)).status_code == 202
    second_code = sender.deliveries[-1][1]
    responses = await asyncio.gather(
        _create(client, first, first_code),
        _create(client, second, second_code),
    )
    assert sorted(response.status_code for response in responses) == [201, 409]
    _error(
        next(response for response in responses if response.status_code == 409), 409, "appeal_open"
    )
    async with pool.transaction() as connection:
        cursor = await connection.execute(
            """SELECT appeal.identifier_id, appeal.claim_id, appeal.claimant_id
               FROM public.appeals AS appeal JOIN public.identifiers AS identifier
                 ON identifier.id = appeal.identifier_id
               WHERE identifier.normalized_value = %(phone)s AND appeal.status = 'open'""",
            {"phone": _TARGET},
        )
        rows = await cursor.fetchall()
        assert len(rows) == 1
        with pytest.raises(ConflictError, match="An appeal is already open"):
            await AppealsRepository(connection).create(*rows[0], "HIGH_RISK", _REASON)


async def test_accepting_preexisting_appeal_clears_staff_lock(appeal_api) -> None:
    client, pool, settings, _ = appeal_api
    _, staff = await _actor(pool, settings, 127)
    phone = "+265000000213"
    await _lookup(client, IdentifierStatus.UNDER_APPEAL, phone)
    response = await client.post(f"{_ROOT}/mod/queue/claim", headers=staff, json={"kind": "appeal"})
    claim = response.json()
    assert claim["details"]["identifier_value"] == phone
    accepted = await client.post(
        f"{_ROOT}/mod/appeals/{claim['id']}/decision",
        headers=staff,
        json={
            "decision": "accept",
            "note": "Synthetic accept",
            "claim_token": claim["claim_token"],
        },
    )
    assert accepted.status_code == 204
    await _lookup(client, IdentifierStatus.UNKNOWN, phone)
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT status, locked_by, locked_at FROM public.identifiers "
            "WHERE normalized_value = %(phone)s",
            {"phone": phone},
        )
        assert await cursor.fetchone() == ("DELISTED", None, None)
