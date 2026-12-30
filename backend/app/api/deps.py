from collections.abc import AsyncIterator, Awaitable, Callable
from hmac import compare_digest
from ipaddress import ip_address
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import AsyncConnection
from starlette.datastructures import Headers

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.domain.enums import UserRole
from app.exceptions import AuthenticationError, AuthorizationError, UnavailableError
from app.repositories.users import Account
from app.services.auth_service import authenticated_account


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Database:
    database = request.app.state.database
    if database is None:
        raise UnavailableError()
    return database


async def get_transaction(
    request: Request, database: Annotated[Database, Depends(get_db)]
) -> AsyncIterator[AsyncConnection]:
    async with database.transaction() as connection:
        await set_session_context(connection, actor_id=None, request_id=request.state.request_id)
        yield connection


# Commit before the HTTP response starts so a failed commit cannot produce a success response.
Transaction = Annotated[AsyncConnection, Depends(get_transaction, scope="function")]


def proxy_authenticated(headers: Headers, settings: Settings) -> bool:
    credentials = headers.getlist("X-Proxy-Auth")
    return len(credentials) == 1 and compare_digest(
        credentials[0].encode(), settings.PROXY_SHARED_SECRET.get_secret_value().encode()
    )


def client_ip(request: Request, settings: Annotated[Settings, Depends(get_settings)]) -> str | None:
    peer = request.client.host if request.client is not None else None
    addresses = request.headers.getlist("X-Forwarded-For")
    if len(addresses) == 1 and proxy_authenticated(request.headers, settings):
        address = addresses[0].strip()
        if "%" not in address:
            try:
                return str(ip_address(address))
            except ValueError:
                return peer
    return peer


_bearer = HTTPBearer(scheme_name="bearerAuth", bearerFormat="JWT", auto_error=False)
BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
AppSettings = Annotated[Settings, Depends(get_settings)]


async def _current_account(
    request: Request,
    credentials: BearerCredentials,
    connection: AsyncConnection,
    settings: Settings,
    *,
    lock: bool,
) -> Account:
    if credentials is None:
        raise AuthenticationError()
    account = await authenticated_account(connection, credentials.credentials, settings, lock=lock)
    await set_session_context(connection, actor_id=account.id, request_id=request.state.request_id)
    return account


async def get_current_user(
    request: Request, credentials: BearerCredentials, connection: Transaction, settings: AppSettings
) -> Account:
    return await _current_account(request, credentials, connection, settings, lock=False)


async def _get_current_user_for_update(
    request: Request, credentials: BearerCredentials, connection: Transaction, settings: AppSettings
) -> Account:
    return await _current_account(request, credentials, connection, settings, lock=True)


CurrentUser = Annotated[Account, Depends(get_current_user)]


def require_role(*roles: UserRole, lock: bool = False) -> Callable[..., Awaitable[Account]]:
    load = _get_current_user_for_update if lock else get_current_user

    async def check_role(account: Annotated[Account, Depends(load)]) -> Account:
        if account.role not in roles:
            raise AuthorizationError()
        return account

    return check_role


async def require_verified_phone(account: CurrentUser) -> Account:
    if not account.phone_verified:
        raise AuthorizationError(code="unverified_phone")
    return account


RegistrationProofUser = Annotated[
    Account, Depends(require_role(UserRole.REPORTER, UserRole.MERCHANT, lock=True))
]

VerifiedPhoneUser = Annotated[Account, Depends(require_verified_phone)]
