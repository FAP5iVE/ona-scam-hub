import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from psycopg import sql
from psycopg.errors import ObjectNotInPrerequisiteState
from pydantic import ValidationError

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.domain.enums import UserRole
from app.exceptions import ConflictError, NotFoundError
from app.main import create_app
from app.repositories.moderation import QUEUE_KINDS, ModerationRepository, QueueSpec
from app.repositories.reports import ReportsRepository
from app.schemas.moderation import QueueClaim
from app.security.jwt_tokens import issue_token
from app.services.status_service import recompute_status

_MOD = "/api/v1/mod"
_CLAIM = {"kind": "report"}
_DECISION = {"decision": "reject", "note": "Synthetic decision"}
_INVALID_TOKEN = "00000000-0000-4000-8000-000000000000"
_NOTE = {"note": "Synthetic lock reason"}


@pytest.fixture
async def moderation_api(
    seeded_database: Database, database_settings: Settings
) -> AsyncIterator[tuple[httpx.AsyncClient, Database, Settings]]:
    app = create_app(database_settings)
    app.state.database = seeded_database
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        yield client, seeded_database, database_settings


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


def _error(response: httpx.Response, status: int, code: str) -> None:
    assert response.status_code == status, response.json()
    assert response.json()["error"]["code"] == code


async def _target(pool: Database, phone: str = "+265000000204") -> tuple[int, int]:
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT identifier.id, max(report.id) FROM public.identifiers AS identifier
            JOIN public.reports AS report ON report.identifier_id = identifier.id
            WHERE identifier.normalized_value = %(phone)s AND report.status = 'open'
            GROUP BY identifier.id
            """,
            {"phone": phone},
        )
        row = await cursor.fetchone()
        assert row is not None
        return row[0], row[1]


async def _assign(pool: Database, report_id: int, actor_id: int, *, expired: bool = False) -> str:
    async with pool.transaction() as connection:
        cursor = await connection.execute(
            """
            UPDATE public.reports SET claimed_by = %(actor)s,
                claimed_at = now() - CASE WHEN %(expired)s THEN interval '16 minutes'
                    ELSE interval '0 seconds' END,
                claim_expires_at = now() + CASE WHEN %(expired)s THEN interval '-1 minute'
                    ELSE interval '15 minutes' END
            WHERE id = %(id)s RETURNING claim_token::text
            """,
            {"actor": actor_id, "id": report_id, "expired": expired},
        )
        row = await cursor.fetchone()
        assert row is not None
        return row[0]


async def test_twenty_concurrent_claim_pairs_take_distinct_report_rows(
    seeded_database: Database, database_settings: Settings
) -> None:
    first, _ = await _actor(seeded_database, database_settings, 127)
    second, _ = await _actor(seeded_database, database_settings, 128)
    for _ in range(20):
        ready = asyncio.Barrier(2)

        async def claim(actor: int, barrier: asyncio.Barrier = ready) -> tuple[int, str]:
            async with seeded_database.transaction() as connection:
                await set_session_context(connection, actor_id=actor, request_id="synthetic-race")
                claimed = await ModerationRepository(connection).claim_next("report", actor)
                assert claimed is not None
                await barrier.wait()  # Both claims must be held before either transaction commits.
                return claimed.id, claimed.token

        claims = await asyncio.wait_for(asyncio.gather(claim(first), claim(second)), timeout=10)
        assert claims[0][0] != claims[1][0]
        assert claims[0][1] != claims[1][1]
        for actor, (item_id, token) in zip((first, second), claims, strict=True):
            async with seeded_database.transaction() as connection:
                await ModerationRepository(connection).release("report", item_id, actor, token)


async def test_claim_lease_expiry_and_reassignment_rejects_stale_actor(moderation_api) -> None:
    client, pool, settings = moderation_api
    first, first_headers = await _actor(pool, settings, 127)
    second, second_headers = await _actor(pool, settings, 128)
    counts = (await client.get(f"{_MOD}/queue/counts", headers=first_headers)).json()["counts"]
    report_count = next(count["available"] for count in counts if count["kind"] == "report")
    assert report_count > 1
    claimed = await client.post(f"{_MOD}/queue/claim", json=_CLAIM, headers=first_headers)
    assert claimed.status_code == 200 and claimed.headers["Cache-Control"] == "no-store"
    claim = claimed.json()
    assert set(claim) == {"kind", "id", "claim_expires_at", "summary", "claim_token", "details"}
    assert set(claim["details"]) == {
        "kind",
        "identifier_id",
        "identifier_type",
        "identifier_value",
        "channel",
        "tag_labels",
        "description",
        "brand",
        "created_at",
    }
    assert claim["details"]["kind"] == "report"
    assert claim["details"]["identifier_value"]
    assert claim["details"]["tag_labels"]
    with pytest.raises(ValidationError):
        QueueClaim.model_validate_json(
            claimed.text.replace('"kind":"report"', '"kind":"appeal"', 1)
        )
    token = claim["claim_token"]
    decision = {**_DECISION, "claim_token": token}
    expiry = datetime.fromisoformat(claim["claim_expires_at"])
    assert timedelta(minutes=14) < expiry - datetime.now(UTC) <= timedelta(minutes=15)
    release = {"kind": "report", "id": claim["id"], "claim_token": token}
    decision_path = f"{_MOD}/reports/{claim['id']}/decision"
    _error(
        await client.post(f"{_MOD}/queue/release", headers=second_headers, json=release),
        409,
        "claim_conflict",
    )
    _error(
        await client.post(decision_path, headers=second_headers, json=decision),
        409,
        "claim_conflict",
    )

    await _assign(pool, int(claim["id"]), first, expired=True)
    _error(
        await client.post(decision_path, headers=first_headers, json=decision),
        409,
        "claim_conflict",
    )
    replacement = await client.post(f"{_MOD}/queue/claim", headers=second_headers, json=_CLAIM)
    assert replacement.status_code == 200 and replacement.json()["id"] == claim["id"]
    assert replacement.json()["claim_token"] != token
    _error(
        await client.post(f"{_MOD}/queue/release", headers=first_headers, json=release),
        409,
        "claim_conflict",
    )
    assert (
        await client.post(
            f"{_MOD}/queue/release",
            headers=second_headers,
            json={**release, "claim_token": replacement.json()["claim_token"]},
        )
    ).status_code == 204
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT claimed_by, claim_expires_at, claim_token FROM public.reports "
            "WHERE id = %(id)s",
            {"id": int(claim["id"])},
        )
        assert await cursor.fetchone() == (None, None, None)
        cursor = await connection.execute(
            """
            SELECT count(*) FROM public.audit_log WHERE target_type = 'reports'
                AND target_id = %(id)s AND actor_id = %(actor)s AND action = 'update'
            """,
            {"id": int(claim["id"]), "actor": second},
        )
        assert (await cursor.fetchone())[0] >= 2


async def test_report_decision_drops_risk_audits_actor_and_lock_survives_recompute(
    moderation_api,
) -> None:
    client, pool, settings = moderation_api
    moderator, headers = await _actor(pool, settings, 127)
    identifier_id, report_id = await _target(pool)
    token = await _assign(pool, report_id, moderator)
    decision = {**_DECISION, "claim_token": token}
    path = f"{_MOD}/reports/{report_id}/decision"
    decided = await client.post(path, headers=headers, json=decision)
    assert decided.status_code == 204 and decided.content == b""
    request_id = decided.headers["X-Request-ID"]
    lookup_body = {"type": "phone", "value": "+265000000204"}
    lookup = await client.post("/api/v1/lookup", json=lookup_body)
    assert lookup.json()["status"] == "PENDING_REVIEW" and "report_count" not in lookup.json()
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT status, claimed_by, reviewed_by, review_note FROM public.reports
            WHERE id = %(id)s
            """,
            {"id": report_id},
        )
        assert await cursor.fetchone() == ("rejected", None, moderator, _DECISION["note"])
        cursor = await connection.execute(
            """
            SELECT target_type FROM public.audit_log WHERE actor_id = %(actor)s
                AND request_id = %(request)s AND action = 'update'
            """,
            {"actor": moderator, "request": request_id},
        )
        assert {row[0] for row in await cursor.fetchall()} == {"reports", "identifiers"}
    _error(await client.post(path, headers=headers, json=decision), 409, "claim_conflict")
    _error(
        await client.post(f"{_MOD}/reports/999999/decision", headers=headers, json=decision),
        404,
        "not_found",
    )

    lock_path = f"{_MOD}/identifiers/{identifier_id}/lock"
    unlock_path = f"{_MOD}/identifiers/{identifier_id}/unlock"
    _error(await client.post(unlock_path, headers=headers, json=_NOTE), 409, "conflict")
    locked = await client.post(lock_path, headers=headers, json=_NOTE)
    assert locked.status_code == 204
    _error(await client.post(lock_path, headers=headers, json=_NOTE), 409, "conflict")
    async with pool.transaction() as connection:
        identifier = await recompute_status(connection, identifier_id)
        assert identifier.status == "HIGH_RISK" and identifier.locked_by == moderator
        cursor = await connection.execute(
            """
            SELECT count(*) FROM public.audit_log WHERE target_type = 'identifiers'
                AND target_id = %(id)s AND request_id = %(request)s AND actor_id = %(actor)s
            """,
            {"id": identifier_id, "request": locked.headers["X-Request-ID"], "actor": moderator},
        )
        assert (await cursor.fetchone())[0] >= 1
    unlocked = await client.post(
        unlock_path, headers=headers, json={"note": "Synthetic unlock reason"}
    )
    assert unlocked.status_code == 204
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """SELECT action, note, actor_id, request_id FROM public.identifier_lock_notes
               WHERE identifier_id = %(id)s ORDER BY id""",
            {"id": identifier_id},
        )
        assert await cursor.fetchall() == [
            ("lock", _NOTE["note"], moderator, locked.headers["X-Request-ID"]),
            ("unlock", "Synthetic unlock reason", moderator, unlocked.headers["X-Request-ID"]),
        ]
    async with pool.transaction() as connection:
        with pytest.raises(ObjectNotInPrerequisiteState):
            async with connection.transaction():
                await connection.execute("DELETE FROM public.identifier_lock_notes")
    lookup = await client.post("/api/v1/lookup", json=lookup_body)
    assert lookup.json()["status"] == "PENDING_REVIEW"
    assert "Synthetic lock reason" not in lookup.text
    assert "Synthetic unlock reason" not in lookup.text


async def test_roles_empty_queue_and_evidence_have_contract_responses(
    moderation_api, monkeypatch
) -> None:
    client, pool, settings = moderation_api
    _, reporter_headers = await _actor(pool, settings, 116)
    _, staff_headers = await _actor(pool, settings, 127)
    _error(await client.get(f"{_MOD}/queue/counts"), 401, "auth_invalid")
    _error(await client.get(f"{_MOD}/queue/counts", headers=reporter_headers), 403, "forbidden")
    _error(await client.get(f"{_MOD}/evidence/1", headers=staff_headers), 404, "not_found")
    _error(
        await client.post(f"{_MOD}/queue/claim", headers=staff_headers, json={"kind": "missing"}),
        422,
        "validation_error",
    )
    _error(
        await client.post(f"{_MOD}/identifiers/1/lock", headers=staff_headers, json={"note": "  "}),
        422,
        "validation_error",
    )
    _error(
        await client.post(
            f"{_MOD}/reports/1/decision",
            headers=reporter_headers,
            json={**_DECISION, "claim_token": _INVALID_TOKEN},
        ),
        403,
        "forbidden",
    )
    monkeypatch.delitem(QUEUE_KINDS, "appeal", raising=False)
    response = await client.post(
        f"{_MOD}/queue/claim", headers=staff_headers, json={"kind": "appeal"}
    )
    assert response.status_code == 204 and response.content == b""
    _error(
        await client.post(
            f"{_MOD}/queue/release",
            headers=staff_headers,
            json={"kind": "appeal", "id": "1", "claim_token": _INVALID_TOKEN},
        ),
        409,
        "claim_conflict",
    )
    _error(
        await client.post(
            f"{_MOD}/queue/release",
            headers=staff_headers,
            json={"kind": "report", "id": "999999", "claim_token": _INVALID_TOKEN},
        ),
        409,
        "claim_conflict",
    )
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.reports SET status = 'retracted' WHERE status = 'open'"
        )
    response = await client.post(f"{_MOD}/queue/claim", headers=staff_headers, json=_CLAIM)
    assert response.status_code == 204


async def test_registered_kind_uses_same_claim_protocol_and_excludes_own_submission(
    seeded_database: Database, database_settings: Settings, monkeypatch
) -> None:
    moderator, _ = await _actor(seeded_database, database_settings, 127)
    monkeypatch.setitem(
        QUEUE_KINDS,
        "appeal",
        QueueSpec(
            "appeals",
            "status",
            "open",
            "created_at",
            sql.SQL("queue.claimant_id"),
            "An appeal is ready for review.",
        ),
    )
    async with seeded_database.transaction() as connection:
        repo = ModerationRepository(connection)
        appeal = await repo.claim_next("appeal", moderator)
        assert appeal is not None
        await repo.decide_claim(
            "appeal", appeal.id, moderator, appeal.token, "reject", "Synthetic rejection"
        )
        assert await repo.claim_next("appeal", moderator) is None
        with pytest.raises(NotFoundError):
            await repo.decide_claim(
                "appeal", 999999, moderator, appeal.token, "reject", "Synthetic rejection"
            )
        with pytest.raises(ConflictError):
            await repo.decide_claim(
                "appeal", appeal.id, moderator, appeal.token, "accept", "Synthetic decision"
            )
        cursor = await connection.execute(
            "SELECT reporter_id, id FROM public.reports WHERE status = 'open' ORDER BY id LIMIT 1"
        )
        owner_id, report_id = await cursor.fetchone()
        cursor = await connection.execute(
            """
            UPDATE public.reports SET claimed_by = %(actor)s, claimed_at = now(),
                claim_expires_at = now() + interval '15 minutes' WHERE id = %(id)s
                RETURNING claim_token::text
            """,
            {"id": report_id, "actor": owner_id},
        )
        own_token = (await cursor.fetchone())[0]
        with pytest.raises(ConflictError):
            await repo.decide_claim(
                "report", report_id, owner_id, own_token, "accept", "Synthetic self-review"
            )


async def test_same_actor_reacquisition_rejects_stale_token(moderation_api) -> None:
    client, pool, settings = moderation_api
    actor, headers = await _actor(pool, settings, 127)
    original = (await client.post(f"{_MOD}/queue/claim", headers=headers, json=_CLAIM)).json()
    await _assign(pool, int(original["id"]), actor, expired=True)
    replacement = (await client.post(f"{_MOD}/queue/claim", headers=headers, json=_CLAIM)).json()
    assert original["id"] == replacement["id"]
    assert original["claim_token"] != replacement["claim_token"]
    release = {"kind": "report", "id": original["id"], "claim_token": original["claim_token"]}
    path = f"{_MOD}/reports/{original['id']}/decision"
    _error(
        await client.post(f"{_MOD}/queue/release", headers=headers, json=release),
        409,
        "claim_conflict",
    )
    _error(
        await client.post(
            path, headers=headers, json={**_DECISION, "claim_token": original["claim_token"]}
        ),
        409,
        "claim_conflict",
    )
    _error(await client.post(path, headers=headers, json=_DECISION), 422, "validation_error")
    _error(
        await client.post(path, headers=headers, json={**_DECISION, "claim_token": "invalid"}),
        422,
        "validation_error",
    )
    _error(
        await client.post(path, headers=headers, json={**_DECISION, "claim_token": str(uuid4())}),
        409,
        "claim_conflict",
    )
    assert (
        await client.post(
            path, headers=headers, json={**_DECISION, "claim_token": replacement["claim_token"]}
        )
    ).status_code == 204


async def test_registered_cases_contain_only_kind_specific_staff_details(
    moderation_api, monkeypatch
) -> None:
    client, pool, settings = moderation_api
    _, headers = await _actor(pool, settings, 127)
    monkeypatch.setitem(
        QUEUE_KINDS,
        "appeal",
        QueueSpec(
            "appeals",
            "status",
            "open",
            "created_at",
            sql.SQL("queue.claimant_id"),
            "An appeal is ready for review.",
        ),
    )
    monkeypatch.setitem(
        QUEUE_KINDS,
        "merchant_verification",
        QueueSpec(
            "merchant_verifications",
            "status",
            "pending",
            "submitted_at",
            sql.SQL("(SELECT owner_id FROM public.merchants WHERE id=queue.merchant_id)"),
            "A merchant verification is ready for review.",
        ),
    )
    monkeypatch.setitem(
        QUEUE_KINDS,
        "review_comment",
        QueueSpec(
            "reviews",
            "comment_status",
            "pending",
            "created_at",
            sql.SQL("queue.reviewer_id"),
            "A review comment is ready for review.",
        ),
    )
    async with pool.transaction() as connection:
        await connection.execute(
            """INSERT INTO public.merchant_verifications (merchant_id, note)
               SELECT id, 'Synthetic verification note' FROM public.merchants ORDER BY id LIMIT 1"""
        )
        await connection.execute(
            """UPDATE public.reviews SET comment = 'Synthetic pending comment',
                   comment_status = 'pending'
               WHERE id = (SELECT min(id) FROM public.reviews)"""
        )
    expected = {
        "appeal": {
            "kind",
            "identifier_id",
            "identifier_type",
            "identifier_value",
            "prior_status",
            "reason",
            "created_at",
        },
        "merchant_verification": {"kind", "merchant_slug", "merchant_name", "note", "submitted_at"},
        "review_comment": {
            "kind",
            "merchant_slug",
            "merchant_name",
            "rating",
            "tag_labels",
            "comment",
            "created_at",
        },
    }
    for kind, fields in expected.items():
        claimed = await client.post(f"{_MOD}/queue/claim", headers=headers, json={"kind": kind})
        assert claimed.status_code == 200 and claimed.headers["Cache-Control"] == "no-store"
        body = claimed.json()
        assert set(body["details"]) == fields
        assert body["details"]["kind"] == kind
        assert (
            await client.post(
                f"{_MOD}/queue/release",
                headers=headers,
                json={
                    "kind": kind,
                    "id": body["id"],
                    "claim_token": body["claim_token"],
                },
            )
        ).status_code == 204


async def test_terminal_report_updates_clear_the_active_claim(
    seeded_database: Database, database_settings: Settings
) -> None:
    moderator, _ = await _actor(seeded_database, database_settings, 127)
    identifier_id, first_report = await _target(seeded_database)
    await _assign(seeded_database, first_report, moderator)
    async with seeded_database.transaction() as connection:
        cursor = await connection.execute(
            "SELECT reporter_id FROM public.reports WHERE id = %(id)s",
            {"id": first_report},
        )
        row = await cursor.fetchone()
        assert row is not None
        assert await ReportsRepository(connection).retract(first_report, row[0]) is not None
    _, second_report = await _target(seeded_database)
    await _assign(seeded_database, second_report, moderator)
    async with seeded_database.transaction() as connection:
        assert await ReportsRepository(connection).mark_superseded_for_identifier(identifier_id) > 0
        cursor = await connection.execute(
            """SELECT claimed_by, claimed_at, claim_expires_at, claim_token
               FROM public.reports WHERE id = ANY(%(ids)s)""",
            {"ids": [first_report, second_report]},
        )
        assert await cursor.fetchall() == [(None, None, None, None), (None, None, None, None)]
