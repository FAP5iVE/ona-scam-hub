import asyncio
import logging
from ipaddress import IPv6Address, ip_address
from typing import Any

from fastapi import Request
from fastapi.routing import APIRoute
from fastapi.security.utils import get_authorization_scheme_param
from psycopg.errors import InsufficientPrivilege, UndefinedTable

from app.api.deps import AppSettings, client_ip, get_db
from app.config import Settings
from app.db.database import Database
from app.domain.enums import IdentifierType
from app.domain.normalization import normalize
from app.exceptions import (
    AuthenticationError,
    DomainError,
    RateLimitError,
    UnavailableError,
    ValidationDomainError,
)
from app.security.jwt_tokens import read_token
from app.services.rate_limit_service import Quota, charge_quotas, prune_counters

logger = logging.getLogger(__name__)

_MINUTE = 60
_HOUR = 60 * _MINUTE
_READ_BUDGET = (120, _MINUTE)
_IP_QUOTAS = {
    "lookup": (20, _MINUTE),
    "login": (20, 15 * _MINUTE),
    "otp": (10, _HOUR),
    "register": (5, _HOUR),
    "reads": _READ_BUDGET,
    "auth": _READ_BUDGET,
    "merchant_write": _READ_BUDGET,
    "staff": _READ_BUDGET,
}
_ACCOUNT_WRITES = {"auth", "merchant_write", "staff"}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_OTP_REQUESTS = {"requestOtp", "requestMerchantOtp", "startAppeal"}
_GROUPS = _IP_QUOTAS.keys() | {"report_submit", "none"}
_LIMIT_EVENTS = {
    "ip": "rate_limit_ip",
    "phone": "rate_limit_phone",
    "phone_ip": "rate_limit_phone_ip",
    "account": "rate_limit_account",
}


def _peer(request: Request, settings: Settings) -> str:
    address = client_ip(request, settings)
    if address is None:
        return "unknown"
    try:
        parsed = ip_address(address)
    except ValueError:
        return "unknown"
    if isinstance(parsed, IPv6Address) and parsed.ipv4_mapped is not None:
        return str(parsed.ipv4_mapped)
    return str(parsed)


async def _body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _phone(body: dict[str, Any], operation: str | None) -> str | None:
    if operation == "startAppeal":
        identifier = body.get("identifier")
        raw = (
            identifier.get("value")
            if isinstance(identifier, dict) and identifier.get("type") == "phone"
            else None
        )
    else:
        raw = body.get("phone")
    if not isinstance(raw, str):
        return None
    try:
        return normalize(IdentifierType.PHONE, raw).normalized_value
    except ValidationDomainError:
        return None


def _account_subject(
    request: Request, group: str, body: dict[str, Any], settings: Settings
) -> str | None:
    scheme, access_token = get_authorization_scheme_param(request.headers.get("Authorization"))
    try:
        if group == "auth" and isinstance(refresh_token := body.get("refresh_token"), str):
            return str(read_token(refresh_token, "refresh", settings).user_id)
        if scheme.lower() == "bearer":
            return str(read_token(access_token, "access", settings).user_id)
    except AuthenticationError:
        # This layer only selects quotas. Route dependencies own authentication and errors.
        return None
    return None


async def enforce_rate_limit(request: Request, settings: AppSettings) -> None:
    route = request.scope.get("route")
    if not isinstance(route, APIRoute):
        raise DomainError()
    group = (route.openapi_extra or {}).get("x-rate-limit-group")
    if not isinstance(group, str) or group not in _GROUPS:
        raise DomainError()
    if group == "none":
        return

    quotas = []
    needs_phone = group == "login" or (group == "otp" and route.operation_id in _OTP_REQUESTS)
    body = await _body(request) if needs_phone or group == "auth" else {}
    if group in _IP_QUOTAS:
        peer = _peer(request, settings)
        quotas.append(Quota(group, "ip", peer, *_IP_QUOTAS[group]))
        if needs_phone and (phone := _phone(body, route.operation_id)) is not None:
            if group == "login":
                quotas.append(Quota(group, "phone_ip", f"{phone}\0{peer}", 5, 15 * _MINUTE))
            else:
                quotas.append(Quota(group, "phone", phone, 3, 10 * _MINUTE))

    if group in {"lookup", "report_submit"} or (
        group in _ACCOUNT_WRITES and request.method not in _SAFE_METHODS
    ):
        account = _account_subject(request, group, body, settings)
        if account is not None:
            ceiling, interval = {"lookup": (200, _HOUR), "report_submit": (10, _HOUR)}.get(
                group, (20, _MINUTE)
            )
            quotas.append(Quota(group, "account", account, ceiling, interval))

    if not quotas:
        return
    exhausted = await charge_quotas(
        get_db(request), quotas, settings.IDENTIFIER_HMAC_KEY.get_secret_value()
    )
    if exhausted is not None:
        logger.info(_LIMIT_EVENTS[exhausted.kind])
        raise RateLimitError(retry_after_seconds=exhausted.retry_after)


async def maintain_rate_limits(database: Database) -> None:
    while True:
        try:
            await prune_counters(database)
        except (UnavailableError, UndefinedTable, InsufficientPrivilege):
            logger.warning("rate_limit_cleanup_unavailable")
        await asyncio.sleep(_HOUR)
