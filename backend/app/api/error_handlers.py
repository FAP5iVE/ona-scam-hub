import logging
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.exceptions import DomainError, NotFoundError, RateLimitError, ValidationDomainError

logger = logging.getLogger(__name__)


def _error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    details: dict[str, str] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    logger.info("request_failed", extra={"error_code": code, "http_status": int(status)})
    error: dict[str, str | dict[str, str]] = {
        "code": code,
        "message": message,
        "request_id": request.state.request_id,
    }
    if details is not None:
        error["details"] = details
    return JSONResponse({"error": error}, status_code=status, headers=headers)


async def domain_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    headers = (
        {"Retry-After": str(exc.retry_after_seconds)} if isinstance(exc, RateLimitError) else None
    )
    return _error_response(
        request, exc.http_status, exc.code, exc.message, details=exc.details, headers=headers
    )


async def request_validation_error(request: Request, exc: Exception) -> JSONResponse:
    return await domain_error(request, ValidationDomainError())


async def route_not_found(request: Request, exc: Exception) -> JSONResponse:
    return await domain_error(request, NotFoundError())


async def method_not_allowed(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    allow = next(
        (value for key, value in (exc.headers or {}).items() if key.lower() == "allow"), None
    )
    return _error_response(
        request,
        HTTPStatus.METHOD_NOT_ALLOWED,
        "method_not_allowed",
        "Method not allowed.",
        headers={"Allow": allow} if allow is not None else None,
    )


async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("unexpected_error")
    return await domain_error(request, DomainError())
