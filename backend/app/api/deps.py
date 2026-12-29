from collections.abc import AsyncIterator
from hmac import compare_digest
from ipaddress import ip_address
from typing import Annotated

from fastapi import Depends, Request
from psycopg import AsyncConnection
from starlette.datastructures import Headers

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.exceptions import UnavailableError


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
