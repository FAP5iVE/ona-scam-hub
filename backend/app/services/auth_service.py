from asyncio import to_thread

from psycopg import AsyncConnection

from app.config import Settings
from app.domain.enums import IdentifierType
from app.domain.normalization import normalize
from app.exceptions import AuthenticationError, ConflictError, ValidationDomainError
from app.repositories.users import Account, UsersRepository
from app.security.jwt_tokens import read_token
from app.security.passwords import hash_password, needs_rehash, validate_password, verify_password
from app.services.token_service import SessionTokens, create_session


async def register_account(
    connection: AsyncConnection, phone: str, password: str, settings: Settings
) -> tuple[Account, SessionTokens]:
    canonical = normalize(IdentifierType.PHONE, phone).normalized_value
    validate_password(password, canonical)
    encoded = await to_thread(hash_password, password)
    account = await UsersRepository(connection).register(canonical, encoded)
    if account is None:
        raise ConflictError(code="duplicate_phone")
    return account, await create_session(connection, account, settings)


async def login_account(
    connection: AsyncConnection, phone: str, password: str, settings: Settings
) -> tuple[Account, SessionTokens]:
    users = UsersRepository(connection)
    try:
        canonical = normalize(IdentifierType.PHONE, phone).normalized_value
    except ValidationDomainError:
        # Match the work of a lookup miss even when the supplied phone cannot be normalized.
        canonical = ""
    account = await users.by_phone(canonical)
    encoded = account.password_hash if account is not None and account.is_active else None
    matches = await to_thread(verify_password, password, encoded)
    if not matches or account is None or encoded is None:
        raise AuthenticationError(code="invalid_credentials")
    current = await users.lock_by_id(account.id)
    if current is None or not current.is_active or current.password_hash != encoded:
        raise AuthenticationError(code="invalid_credentials")
    if needs_rehash(encoded):
        await users.replace_password_hash(current.id, await to_thread(hash_password, password))
    return current, await create_session(connection, current, settings)


async def authenticated_account(
    connection: AsyncConnection, value: str, settings: Settings, *, lock: bool = False
) -> Account:
    claims = read_token(value, "access", settings)
    users = UsersRepository(connection)
    account = await (users.lock_by_id(claims.user_id) if lock else users.by_id(claims.user_id))
    if account is None or not account.is_active:
        raise AuthenticationError()
    return account
