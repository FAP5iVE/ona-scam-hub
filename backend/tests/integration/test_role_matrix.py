import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import Depends

from app.api.deps import Transaction, VerifiedPhoneUser, require_role
from app.api.routers.auth import get_otp_sender
from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.domain.keys import lookup_key
from app.main import create_app
from app.middleware.rate_limit import enforce_rate_limit
from app.security.jwt_tokens import issue_token
from app.security.otp_sender import OtpSender
from app.security.passwords import hash_password
from tests.database_setup import reset_rows

pytestmark = pytest.mark.usefixtures("isolated_logging")
_CONTRACT = Path(__file__).resolve().parents[3] / "contracts/openapi.v1.yaml"
_PREFIX = "/api/v1"
_PASSPHRASE = "synthetic role matrix passphrase"
_SEED_PHONES = {
    UserRole.REPORTER: "+265000000801",
    UserRole.MERCHANT: "+265000000802",
    UserRole.MODERATOR: "+265000000803",
    UserRole.ADMIN: "+265000000804",
}


class _CaptureSender(OtpSender):
    def __init__(self) -> None:
        self.code: str | None = None

    async def send(self, phone: str, code: str) -> None:
        self.code = code


async def _make_accounts(pool: Database) -> dict[UserRole, int]:
    encoded = hash_password(_PASSPHRASE)
    accounts = {}
    async with pool.transaction() as connection:
        await reset_rows(connection)
        for role, phone in _SEED_PHONES.items():
            row = await connection.execute(
                """
                INSERT INTO public.users (role, phone_normalized, password_hash)
                VALUES (%(role)s, %(phone)s, %(encoded)s)
                RETURNING id
                """,
                {"role": str(role), "phone": phone, "encoded": encoded},
            )
            (accounts[role],) = await row.fetchone()
    return accounts


def _headers(user_id: int, role: UserRole, settings: Settings) -> dict[str, str]:
    token = issue_token(user_id, role, "access", settings, datetime.now(UTC))
    return {"Authorization": f"Bearer {token}"}


async def _report_fixture(
    client: httpx.AsyncClient, headers: dict[str, str], sequence: int
) -> dict:
    tags = await client.get(f"{_PREFIX}/tags", params={"kind": "scam"})
    return {
        "identifier": {"type": "website", "value": f"role-report-{sequence}.example.test"},
        "tag_ids": [tags.json()["items"][0]["id"]],
        "channel": "website",
    }


async def _operation_body(
    operation: str,
    client: httpx.AsyncClient,
    sender: _CaptureSender,
    role: UserRole | None,
    allowed: bool,
    sequence: int,
) -> dict[str, Any] | None:
    credentials = {"phone": _SEED_PHONES[UserRole.REPORTER], "password": _PASSPHRASE}
    if operation == "lookup":
        return {"type": "website", "value": "lookup-role.example.test"}
    if operation == "register":
        return {**credentials, "phone": f"+265000000{850 + sequence:03d}"}
    if operation == "login":
        return credentials
    if operation == "refresh":
        login = await client.post(f"{_PREFIX}/auth/login", json=credentials)
        assert login.status_code == 200
        return {"refresh_token": login.json()["refresh_token"]}
    if operation == "logout":
        return {"refresh_token": "nonexistent synthetic refresh credential"}
    if operation == "requestOtp":
        return {"phone": "+265000000899"}
    if operation == "createMerchant":
        return {"slug": "matrix-merchant", "name": "Synthetic shop"}
    if operation == "updateMerchant":
        return {"name": "Updated synthetic shop"}
    if operation == "requestMerchantOtp":
        return {"phone": "+265000000898"}
    if operation == "verifyMerchantPhone":
        return {"code": sender.code if allowed and sender.code else "000000"}
    if operation == "verifyOtp":
        if allowed:
            sender.code = None
            started = await client.post(
                f"{_PREFIX}/auth/otp/request", json={"phone": _SEED_PHONES[role]}
            )
            assert started.status_code == 202 and sender.code is not None
            return {"code": sender.code}
        return {"code": "000000"}
    if operation in {"claimQueue", "releaseQueue"}:
        return {
            "kind": "report",
            **(
                {"id": "1", "claim_token": "00000000-0000-4000-8000-000000000000"}
                if operation == "releaseQueue"
                else {}
            ),
        }
    if operation == "submitMerchantVerification":
        return {"note": "Synthetic business verification"}
    if operation == "replyReview":
        return {"text": "Synthetic reply"}
    if operation in {"decideReport", "decideAppeal", "decideMerchantVerification", "decideReview"}:
        return {
            "decision": "accept",
            "note": "Synthetic matrix decision",
            "claim_token": "00000000-0000-4000-8000-000000000000",
        }
    if operation in {"lockIdentifier", "unlockIdentifier"}:
        return {"note": "Synthetic matrix lock decision"}
    return None


async def _moderation_target(
    pool: Database, operation: str, actor_id: int, reporter_id: int, sequence: int
) -> tuple[str, str | None]:
    host = f"role-{operation.lower()}-{sequence}.example.test"
    async with pool.transaction() as connection:
        cursor = await connection.execute(
            """
            INSERT INTO public.identifiers (type, normalized_value, lookup_key,
                locked_by, locked_at)
            VALUES ('website', %(host)s, public.digest(%(host)s, 'sha256'), %(locked)s,
                CASE WHEN %(locked)s::bigint IS NULL THEN NULL ELSE now() END)
            RETURNING id
            """,
            {"host": host, "locked": actor_id if operation == "unlockIdentifier" else None},
        )
        row = await cursor.fetchone()
        assert row is not None
        identifier_id = row[0]
        if operation not in {"releaseQueue", "decideReport"}:
            return str(identifier_id), None
        cursor = await connection.execute(
            """
            INSERT INTO public.reports (identifier_id, reporter_id, channel, cycle,
                claimed_by, claimed_at, claim_expires_at)
            VALUES (%(identifier)s, %(reporter)s, 'website', 1, %(actor)s, now(),
                now() + interval '15 minutes') RETURNING id, claim_token::text
            """,
            {"identifier": identifier_id, "reporter": reporter_id, "actor": actor_id},
        )
        row = await cursor.fetchone()
        assert row is not None
        return str(row[0]), row[1]


async def _appeal_subject(
    pool: Database, settings: Settings, staff_id: int, number: int
) -> dict[str, str]:
    phone = f"+265000000{number:03d}"
    key = lookup_key("phone", phone, settings.IDENTIFIER_HMAC_KEY.get_secret_value())
    async with pool.transaction() as connection:
        await connection.execute(
            """
            INSERT INTO public.identifiers (type, normalized_value, lookup_key, status,
                locked_by, locked_at, last_flagged_at)
            VALUES ('phone', %(phone)s, %(key)s, 'HIGH_RISK', %(staff)s, now(), now())
            """,
            {"phone": phone, "key": key, "staff": staff_id},
        )
    return {"type": "phone", "value": phone}


async def _appeal_body(
    client: httpx.AsyncClient,
    sender: _CaptureSender,
    headers: dict[str, str],
    subject: dict[str, str],
) -> dict[str, Any]:
    sender.code = None
    started = await client.post(
        f"{_PREFIX}/appeals/start", headers=headers, json={"identifier": subject}
    )
    assert started.status_code == 202 and sender.code is not None
    return {"identifier": subject, "code": sender.code, "reason": "Synthetic appeal"}


def _operations(app_schema: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    contract = json.loads(_CONTRACT.read_text())
    operations = []
    for path, methods in app_schema["paths"].items():
        if not path.startswith(f"{_PREFIX}/"):
            continue
        for method, installed in methods.items():
            expected = contract["paths"][path.removeprefix(_PREFIX)][method]
            assert installed["x-roles"] == expected["x-roles"], (method, path)
            assert installed["operationId"] == expected["operationId"], (method, path)
            operations.append((path, method, expected))
    assert operations
    return operations


async def test_each_implemented_operation_enforces_its_contract_role_matrix(
    database_settings: Settings,
) -> None:
    app = create_app(database_settings)
    sender = _CaptureSender()
    app.dependency_overrides[get_otp_sender] = lambda: sender
    # The matrix repeats login and OTP cases against the same synthetic subjects.
    app.dependency_overrides[enforce_rate_limit] = lambda: None
    operations = _operations(app.openapi())

    async with app.router.lifespan_context(app):
        accounts = await _make_accounts(app.state.database)
        async with app.state.database.transaction() as connection:
            await connection.execute(
                """
                WITH owner AS (
                    INSERT INTO public.users (role, phone_normalized, password_hash)
                    VALUES ('merchant', '+265000000897', 'synthetic-disabled')
                    RETURNING id
                )
                INSERT INTO public.merchants (owner_id, slug, name)
                SELECT id, 'matrix-other-shop', 'Synthetic other shop' FROM owner
                """
            )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            for path, method, expected in operations:
                for sequence, role in enumerate((None, *UserRole)):
                    roles = expected["x-roles"]
                    allowed = "public" in roles or role in roles
                    headers = _headers(accounts[role], role, database_settings) if role else {}
                    if expected["operationId"] == "verifyOtp" and role in {
                        UserRole.REPORTER,
                        UserRole.MERCHANT,
                    }:
                        async with app.state.database.transaction() as connection:
                            await connection.execute(
                                "UPDATE public.users SET phone_verified_at = NULL "
                                "WHERE id = %(id)s",
                                {"id": accounts[role]},
                            )
                    body = await _operation_body(
                        expected["operationId"], client, sender, role, allowed, sequence
                    )
                    operation_id = expected["operationId"]
                    destination = path
                    if operation_id in {
                        "createReport",
                        "retractReport",
                        "createMerchant",
                    } and role in {
                        UserRole.REPORTER,
                        UserRole.MERCHANT,
                    }:
                        async with app.state.database.transaction() as connection:
                            await connection.execute(
                                "UPDATE public.users SET phone_verified_at = now() "
                                "WHERE id = %(id)s",
                                {"id": accounts[role]},
                            )
                    if operation_id == "readMerchant":
                        destination = path.replace("{slug}", "matrix-merchant")
                    if operation_id == "createReview":
                        slug = (
                            "matrix-other-shop" if role is UserRole.MERCHANT else "matrix-merchant"
                        )
                        destination = path.replace("{slug}", slug)
                        review_tags = await client.get(f"{_PREFIX}/tags", params={"kind": "review"})
                        body = {
                            "rating": 4,
                            "tag_ids": [review_tags.json()["items"][0]["id"]],
                            "comment": "Synthetic review comment",
                        }
                    if operation_id == "listReviews":
                        destination = path.replace("{slug}", "matrix-merchant")
                    if operation_id == "replyReview":
                        review_id = "1"
                        if allowed:
                            page = await client.get(f"{_PREFIX}/merchants/matrix-merchant/reviews")
                            assert page.status_code == 200
                            review_id = page.json()["items"][0]["id"]
                        destination = path.replace("{id}", review_id)
                    if operation_id == "decideReview":
                        destination = path.replace("{id}", "1")
                        if allowed:
                            claim = await client.post(
                                f"{_PREFIX}/mod/queue/claim",
                                headers=headers,
                                json={"kind": "review_comment"},
                            )
                            assert claim.status_code == 200
                            destination = path.replace("{id}", claim.json()["id"])
                            assert body is not None
                            body["claim_token"] = claim.json()["claim_token"]
                    if operation_id == "createReport":
                        body = await _report_fixture(client, headers, sequence)
                    if operation_id == "retractReport":
                        identifier = "1"
                        if allowed:
                            report = await client.post(
                                f"{_PREFIX}/reports",
                                headers=headers,
                                json=await _report_fixture(client, headers, 10 + sequence),
                            )
                            assert report.status_code == 201
                            identifier = report.json()["id"]
                        destination = path.replace("{id}", identifier)
                    if operation_id == "changeRole":
                        destination = path.replace("{id}", str(accounts[UserRole.REPORTER]))
                        body = {"role": "reporter"}
                    if operation_id in {
                        "releaseQueue",
                        "decideReport",
                        "lockIdentifier",
                        "unlockIdentifier",
                    }:
                        target_id, claim_token = "1", "00000000-0000-4000-8000-000000000000"
                        if allowed:
                            target_id, token = await _moderation_target(
                                app.state.database,
                                operation_id,
                                accounts[role],
                                accounts[UserRole.REPORTER],
                                sequence,
                            )
                            if token is not None:
                                claim_token = token
                        destination = path.replace("{id}", target_id)
                        if operation_id == "releaseQueue":
                            body = {"kind": "report", "id": target_id, "claim_token": claim_token}
                        if operation_id == "decideReport":
                            assert body is not None
                            body["claim_token"] = claim_token
                    if operation_id in {
                        "startAppeal",
                        "createAppeal",
                        "withdrawAppeal",
                        "decideAppeal",
                    }:
                        offset = {
                            "startAppeal": 860,
                            "createAppeal": 865,
                            "withdrawAppeal": 870,
                            "decideAppeal": 875,
                        }[operation_id]
                        subject = {"type": "phone", "value": f"+265000000{offset + sequence:03d}"}
                        if allowed:
                            subject = await _appeal_subject(
                                app.state.database,
                                database_settings,
                                accounts[UserRole.MODERATOR],
                                offset + sequence,
                            )
                        if operation_id == "startAppeal":
                            body = {"identifier": subject}
                        elif operation_id == "createAppeal":
                            body = (
                                await _appeal_body(client, sender, headers, subject)
                                if allowed
                                else {
                                    "identifier": subject,
                                    "code": "000000",
                                    "reason": "Synthetic appeal",
                                }
                            )
                        else:
                            appeal_id = "1"
                            if allowed:
                                claimant_headers = (
                                    _headers(
                                        accounts[UserRole.REPORTER],
                                        UserRole.REPORTER,
                                        database_settings,
                                    )
                                    if operation_id == "decideAppeal"
                                    else headers
                                )
                                created = await client.post(
                                    f"{_PREFIX}/appeals",
                                    headers=claimant_headers,
                                    json=await _appeal_body(
                                        client, sender, claimant_headers, subject
                                    ),
                                )
                                assert created.status_code == 201, created.json()
                                appeal_id = created.json()["id"]
                                if operation_id == "decideAppeal":
                                    async with app.state.database.transaction() as connection:
                                        row = await connection.execute(
                                            """
                                            UPDATE public.appeals SET claimed_by = %(actor)s,
                                                claimed_at = now(),
                                                    claim_expires_at = now() + interval '15 minutes'
                                            WHERE id = %(id)s RETURNING claim_token::text
                                            """,
                                            {"actor": accounts[role], "id": int(appeal_id)},
                                        )
                                        assert body is not None
                                        body["claim_token"] = (await row.fetchone())[0]
                            destination = path.replace("{id}", appeal_id)
                    if operation_id == "decideMerchantVerification":
                        destination = path.replace("{id}", "1")
                        assert body is not None
                        body["decision"] = "reject"
                        if allowed:
                            queue = {"kind": "merchant_verification"}
                            claim = await client.post(
                                f"{_PREFIX}/mod/queue/claim", headers=headers, json=queue
                            )
                            if claim.status_code == 204:
                                submitted = await client.post(
                                    f"{_PREFIX}/merchants/me/verification",
                                    headers=_headers(
                                        accounts[UserRole.MERCHANT],
                                        UserRole.MERCHANT,
                                        database_settings,
                                    ),
                                    json={"note": "Synthetic business verification"},
                                )
                                assert submitted.status_code == 202
                                claim = await client.post(
                                    f"{_PREFIX}/mod/queue/claim", headers=headers, json=queue
                                )
                            assert claim.status_code == 200
                            destination = path.replace("{id}", claim.json()["id"])
                            body["claim_token"] = claim.json()["claim_token"]
                    if operation_id == "readEvidence":
                        destination = path.replace("{id}", "1")
                    response = await client.request(method, destination, headers=headers, json=body)
                    case = (method, path, role, response.status_code)
                    if allowed:
                        successes = {code for code in expected["responses"] if code.startswith("2")}
                        if operation_id == "readEvidence":
                            assert response.status_code == 404 and not successes, case
                            assert response.json()["error"]["code"] == "not_found", case
                        else:
                            assert str(response.status_code) in successes, case
                    else:
                        assert response.status_code == (401 if role is None else 403), case
                        assert response.json()["error"]["code"] == (
                            "auth_invalid" if role is None else "forbidden"
                        ), case


async def test_verified_phone_and_role_dependencies_use_current_database_state(
    database_settings: Settings,
) -> None:
    app = create_app(database_settings)

    @app.get("/permission-probe", dependencies=[Depends(require_role(UserRole.REPORTER))])
    async def probe(account: VerifiedPhoneUser, connection: Transaction) -> dict[str, str]:
        row = await connection.execute(
            "SELECT current_setting('app.actor_id'), current_setting('app.request_id')"
        )
        actor, request = await row.fetchone()
        assert actor == str(account.id)
        return {"actor": actor, "request": request}

    async with app.router.lifespan_context(app):
        pool = app.state.database
        account_id = (await _make_accounts(pool))[UserRole.REPORTER]
        headers = _headers(account_id, UserRole.REPORTER, database_settings)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            unverified = await client.get("/permission-probe", headers=headers)
            assert unverified.status_code == 403
            assert unverified.json()["error"]["code"] == "unverified_phone"

            async with pool.transaction() as connection:
                await connection.execute(
                    "UPDATE public.users SET phone_verified_at = now() WHERE id = %(id)s",
                    {"id": account_id},
                )
            permitted = await client.get("/permission-probe", headers=headers)
            assert permitted.status_code == 200
            assert permitted.json() == {
                "actor": str(account_id),
                "request": permitted.headers["X-Request-ID"],
            }

            async with pool.transaction() as connection:
                await connection.execute(
                    "UPDATE public.users SET role = 'merchant' WHERE id = %(id)s",
                    {"id": account_id},
                )
            wrong_role = await client.get("/permission-probe", headers=headers)
            assert wrong_role.status_code == 403
            assert wrong_role.json()["error"]["code"] == "forbidden"

            async with pool.transaction() as connection:
                await connection.execute(
                    "UPDATE public.users SET is_active = false WHERE id = %(id)s",
                    {"id": account_id},
                )
            inactive = await client.get(f"{_PREFIX}/auth/me", headers=headers)
            assert inactive.status_code == 401
            assert inactive.json()["error"]["code"] == "auth_invalid"
