import asyncio
import logging
from typing import Any

from fastapi import APIRouter, Request

from app.api.deps import get_db
from app.exceptions import UnavailableError
from app.schemas.errors import ErrorEnvelope
from app.schemas.health import Health, Readiness

logger = logging.getLogger(__name__)
router = APIRouter()

_PROBE_TIMEOUT_SECONDS = 2
_CORRELATION_HEADER = {
    "X-Request-ID": {"required": True, "schema": {"type": "string", "minLength": 1}}
}
_ERROR_HEADERS = {
    **_CORRELATION_HEADER,
    "Cache-Control": {"required": True, "schema": {"type": "string", "const": "no-store"}},
}
_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"headers": _CORRELATION_HEADER},
    500: {"model": ErrorEnvelope, "headers": _ERROR_HEADERS},
    503: {"model": ErrorEnvelope, "headers": _ERROR_HEADERS},
}
_PUBLIC_HEALTH = {
    "x-roles": ["public"],
    "x-rate-limit-group": "none",
    "x-error-codes": ["internal_error", "unavailable"],
    "security": [],
}


async def _migration_version(request: Request) -> int | None:
    try:
        async with asyncio.timeout(_PROBE_TIMEOUT_SECONDS):
            return await get_db(request).migration_version()
    except TimeoutError:
        raise UnavailableError() from None


@router.get("/health", operation_id="health", openapi_extra=_PUBLIC_HEALTH, responses=_RESPONSES)
async def health(request: Request) -> Health:
    try:
        version = await _migration_version(request)
    except UnavailableError:
        health_report = Health(status="ok", database="down", migration_version=None)
    else:
        health_report = Health(status="ok", database="up", migration_version=version)
    logger.info("health_checked")
    return health_report


@router.get("/ready", operation_id="ready", openapi_extra=_PUBLIC_HEALTH, responses=_RESPONSES)
async def ready(request: Request) -> Readiness:
    if await _migration_version(request) is None:
        raise UnavailableError()
    return Readiness(status="ready")
