import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import httpx
import pytest
from argon2 import PasswordHasher

from app.config import Settings
from app.db.database import Database
from app.domain.enums import UserRole
from app.main import create_app
from app.repositories.tokens import TokensRepository
from app.security.jwt_tokens import issue_token
from app.security.passwords import verify_password
from app.services import auth_service
from tests.database_setup import reset_rows

pytestmark = pytest.mark.usefixtures("isolated_logging")
_PHONE = "+265000000103"
_PASSPHRASE = "synthetic password for auth tests"
_AUTH_PATH = "/api/v1/auth"


@pytest.fixture
async def live_auth(
    database_settings: Settings,
) -> AsyncIterator[tuple[httpx.AsyncClient, Database]]:
    app = create_app(database_settings)
    async with app.router.lifespan_context(app):
        pool = app.state.database
        async with pool.transaction() as connection:
            await reset_rows(connection)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://example.test"
        ) as client:
            yield client, pool


async def _register(client: httpx.AsyncClient, phone: str = _PHONE) -> httpx.Response:
    return await client.post(
        f"{_AUTH_PATH}/register", json={"phone": phone, "password": _PASSPHRASE}
    )


async def _refresh(client: httpx.AsyncClient, value: str) -> httpx.Response:
    return await client.post(f"{_AUTH_PATH}/refresh", json={"refresh_token": value})


async def _logout(client: httpx.AsyncClient, value: str) -> httpx.Response:
    return await client.post(f"{_AUTH_PATH}/logout", json={"refresh_token": value})


def _error(response: httpx.Response, expected_status: int) -> dict[str, object]:
    assert response.status_code == expected_status
    assert response.headers["Cache-Control"] == "no-store"
    payload = response.json()["error"]
    assert payload.pop("request_id") == response.headers["X-Request-ID"]
    return payload


async def test_register_normalizes_phone_and_stores_only_encoded_credentials(live_auth) -> None:
    client, pool = live_auth
    response = await _register(client)
    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"
    session = response.json()
    assert set(session) == {"user", "access_token", "refresh_token", "token_type"}
    assert session["token_type"] == "bearer"
    user_id = session["user"]["id"]
    assert session["user"] == {"id": user_id, "role": "reporter", "phone_verified": False}

    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT users.phone_normalized, users.password_hash, refresh_tokens.token_hash
            FROM public.users JOIN public.refresh_tokens ON refresh_tokens.user_id = users.id
            WHERE users.id = %(id)s
            """,
            {"id": int(user_id)},
        )
        phone, password_hash, token_hash = await cursor.fetchone()
        assert phone == _PHONE
        assert password_hash != _PASSPHRASE and verify_password(_PASSPHRASE, password_hash)
        assert token_hash == sha256(session["refresh_token"].encode()).digest()

    duplicate = await _register(client, "0000000103")
    assert _error(duplicate, 409)["code"] == "duplicate_phone"
    me = await client.get(
        f"{_AUTH_PATH}/me", headers={"Authorization": f"Bearer {session['access_token']}"}
    )
    assert me.status_code == 200 and me.json() == session["user"]
    assert me.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    ("password", "reason"),
    [("short text", "invalid_length"), ("a" * 129, "invalid_length"), (_PHONE, "matches_phone")],
)
async def test_registration_password_policy(live_auth, password: str, reason: str) -> None:
    client, _ = live_auth
    response = await client.post(
        f"{_AUTH_PATH}/register", json={"phone": _PHONE, "password": password}
    )
    assert _error(response, 422)["details"] == {"field": "password", "reason": reason}


async def test_login_misses_and_wrong_passwords_each_run_one_verification(
    live_auth, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    client, _ = live_auth
    assert (await _register(client)).status_code == 201
    used_dummy: list[bool] = []

    def observe_verify(password: str, encoded: str | None) -> bool:
        used_dummy.append(encoded is None)
        return verify_password(password, encoded)

    monkeypatch.setattr(auth_service, "verify_password", observe_verify)
    wrong_value = "synthetic wrong credential"
    errors = []
    for phone in (_PHONE, "+265000000104", "invalid phone"):
        response = await client.post(
            f"{_AUTH_PATH}/login", json={"phone": phone, "password": wrong_value}
        )
        errors.append(_error(response, 401))
    assert errors[0] == errors[1] == errors[2]
    assert errors[0]["code"] == "invalid_credentials"
    assert used_dummy == [False, True, True]

    extra = await client.post(
        f"{_AUTH_PATH}/login", json={"phone": _PHONE, "password": wrong_value, "role": "admin"}
    )
    assert _error(extra, 422)["code"] == "validation_error"
    log_lines = capsys.readouterr().err
    for submitted in (_PHONE, _PASSPHRASE, wrong_value):
        assert submitted not in log_lines


async def test_login_accepts_existing_short_password_and_upgrades_old_hash(live_auth) -> None:
    client, pool = live_auth
    assert (await _register(client)).status_code == 201
    previous = PasswordHasher(time_cost=1, parallelism=1, memory_cost=1024).hash("oldpass")
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.users SET password_hash = %(hash)s WHERE phone_normalized = %(phone)s",
            {"hash": previous, "phone": _PHONE},
        )
    response = await client.post(
        f"{_AUTH_PATH}/login", json={"phone": _PHONE, "password": "oldpass"}
    )
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT password_hash FROM public.users WHERE phone_normalized = %(phone)s",
            {"phone": _PHONE},
        )
        (upgraded,) = await cursor.fetchone()
    assert upgraded != previous
    assert verify_password("oldpass", upgraded)


async def test_refresh_replay_commits_revocation_and_leaves_another_family_active(
    live_auth,
) -> None:
    client, _ = live_auth
    registration = (await _register(client)).json()
    login = await client.post(
        f"{_AUTH_PATH}/login", json={"phone": _PHONE, "password": _PASSPHRASE}
    )
    independent = login.json()["refresh_token"]
    original = registration["refresh_token"]
    next_session = await _refresh(client, original)
    assert next_session.status_code == 200
    assert next_session.headers["Cache-Control"] == "no-store"
    replacement = next_session.json()["refresh_token"]
    assert replacement != original

    assert _error(await _refresh(client, original), 401)["code"] == "token_invalid"
    assert _error(await _refresh(client, replacement), 401)["code"] == "token_invalid"
    independent_session = await _refresh(client, independent)
    assert independent_session.status_code == 200

    logout = await _logout(client, independent_session.json()["refresh_token"])
    assert logout.status_code == 204 and logout.content == b""
    assert logout.headers["Cache-Control"] == "no-store"
    assert _error(await _refresh(client, independent_session.json()["refresh_token"]), 401)[
        "code"
    ] == ("token_invalid")
    assert (await _logout(client, "synthetic invalid token")).status_code == 204


async def test_simultaneous_refresh_rotates_once_and_revokes_the_replacement(live_auth) -> None:
    client, pool = live_auth
    original = (await _register(client)).json()["refresh_token"]
    first, second = await asyncio.gather(_refresh(client, original), _refresh(client, original))
    assert sorted([first.status_code, second.status_code]) == [200, 401]
    accepted = first if first.status_code == 200 else second
    denied = second if second.status_code == 401 else first
    assert _error(denied, 401)["code"] == "token_invalid"
    assert _error(await _refresh(client, accepted.json()["refresh_token"]), 401)["code"] == (
        "token_invalid"
    )
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT count(*), count(revoked_at), count(replacement_id) FROM public.refresh_tokens"
        )
        assert await cursor.fetchone() == (2, 2, 1)


async def test_logout_and_refresh_cannot_leave_a_live_token_in_the_same_family(live_auth) -> None:
    client, pool = live_auth
    original = (await _register(client)).json()["refresh_token"]
    rotation, logout = await asyncio.gather(_refresh(client, original), _logout(client, original))
    assert logout.status_code == 204
    if rotation.status_code == 200:
        new_credential = rotation.json()["refresh_token"]
        assert _error(await _refresh(client, new_credential), 401)["code"] == "token_invalid"
    else:
        assert _error(rotation, 401)["code"] == "token_invalid"
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT count(*) FROM public.refresh_tokens WHERE revoked_at IS NULL"
        )
        assert await cursor.fetchone() == (0,)


async def test_refresh_rejects_malformed_wrong_type_untracked_and_expired_tokens(
    live_auth, database_settings: Settings
) -> None:
    client, pool = live_auth
    session = (await _register(client)).json()
    user_id = int(session["user"]["id"])
    head, signature = session["refresh_token"].rsplit(".", 1)
    tampered = head + "." + ("A" if signature[0] != "A" else "B") + signature[1:]
    now = datetime.now(UTC)
    past = now - timedelta(days=database_settings.REFRESH_TOKEN_TTL_DAYS + 1)
    untracked = issue_token(user_id, UserRole.REPORTER, "refresh", database_settings, now)
    expired = issue_token(user_id, UserRole.REPORTER, "refresh", database_settings, past)
    async with pool.transaction() as connection:
        await TokensRepository(connection).issue(
            user_id, uuid4(), sha256(expired.encode()).digest(), past, past + timedelta(days=1)
        )
    for value in ("malformed", tampered, session["access_token"], expired, untracked):
        assert _error(await _refresh(client, value), 401)["code"] == "token_invalid"
    assert (await _refresh(client, session["refresh_token"])).status_code == 200


async def test_me_refuses_missing_wrong_type_expired_and_inactive_user_tokens(
    live_auth, database_settings: Settings
) -> None:
    client, pool = live_auth
    session = (await _register(client)).json()
    user_id = int(session["user"]["id"])
    expired = issue_token(
        user_id,
        UserRole.REPORTER,
        "access",
        database_settings,
        datetime.now(UTC) - timedelta(hours=1),
    )
    for value in (None, session["refresh_token"], expired):
        headers = {"Authorization": f"Bearer {value}"} if value is not None else {}
        denied = await client.get(f"{_AUTH_PATH}/me", headers=headers)
        assert _error(denied, 401)["code"] == "auth_invalid"
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.users SET is_active = false WHERE id = %(id)s", {"id": user_id}
        )
    access = session["access_token"]
    denied = await client.get(f"{_AUTH_PATH}/me", headers={"Authorization": f"Bearer {access}"})
    assert _error(denied, 401)["code"] == "auth_invalid"
    assert _error(await _refresh(client, session["refresh_token"]), 401)["code"] == "token_invalid"
