from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID, uuid4

from psycopg import AsyncConnection

from app.config import Settings
from app.domain.enums import UserRole
from app.exceptions import AuthenticationError
from app.repositories.tokens import TokensRepository
from app.repositories.users import Account, UsersRepository
from app.security.jwt_tokens import issue_token, read_token


@dataclass(frozen=True, slots=True)
class SessionTokens:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)


async def _issue(
    account: Account, family_id: UUID, now: datetime, settings: Settings, tokens: TokensRepository
) -> tuple[int, SessionTokens]:
    role = UserRole(account.role)
    access = issue_token(account.id, role, "access", settings, now)
    refresh = issue_token(account.id, role, "refresh", settings, now)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)
    saved = await tokens.issue(
        account.id, family_id, sha256(refresh.encode()).digest(), now, expires_at
    )
    return saved.id, SessionTokens(access, refresh)


async def create_session(
    connection: AsyncConnection, account: Account, settings: Settings
) -> SessionTokens:
    _, session = await _issue(
        account, uuid4(), datetime.now(UTC), settings, TokensRepository(connection)
    )
    return session


async def rotate_session(
    connection: AsyncConnection, value: str, settings: Settings
) -> tuple[Account, SessionTokens] | None:
    """Return None after replay so the caller commits the revocation before sending a 401."""
    claims = read_token(value, "refresh", settings, allow_expired_refresh=True)
    tokens = TokensRepository(connection)
    record = await tokens.lock_by_digest(sha256(value.encode()).digest(), claims.user_id)
    if record is None or record.revoked_at is not None:
        raise AuthenticationError(code="token_invalid")
    now = datetime.now(UTC)
    if record.rotated_at is not None:
        await tokens.revoke_family(record.family_id, now)
        return None
    if record.expires_at <= now or claims.exp <= int(now.timestamp()):
        raise AuthenticationError(code="token_invalid")
    account = await UsersRepository(connection).by_id(record.user_id)
    if account is None or not account.is_active:
        raise AuthenticationError(code="token_invalid")
    replacement_id, session = await _issue(account, record.family_id, now, settings, tokens)
    await tokens.mark_rotated(record.id, replacement_id, now)
    return account, session


async def close_session(connection: AsyncConnection, value: str, settings: Settings) -> None:
    try:
        claims = read_token(value, "refresh", settings)
    except AuthenticationError:
        return
    tokens = TokensRepository(connection)
    record = await tokens.lock_by_digest(sha256(value.encode()).digest(), claims.user_id)
    if record is not None and record.revoked_at is None:
        await tokens.revoke_family(record.family_id, datetime.now(UTC))
