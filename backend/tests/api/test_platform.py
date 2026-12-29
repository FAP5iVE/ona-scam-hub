import json
from typing import Annotated
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import Depends

from app.api.deps import Transaction, client_ip
from app.config import Settings
from app.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    RateLimitError,
    UnavailableError,
    ValidationDomainError,
)
from app.logging_config import request_id
from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings", "isolated_logging")


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (DomainError(), 500, "internal_error"),
        (ValidationDomainError(details={"field": "phone"}), 422, "validation_error"),
        (ValidationDomainError(code="invalid_cursor"), 400, "invalid_cursor"),
        (AuthenticationError(), 401, "auth_invalid"),
        (AuthorizationError(), 403, "forbidden"),
        (NotFoundError(), 404, "not_found"),
        (ConflictError(), 409, "conflict"),
        (BusinessRuleError(), 409, "conflict"),
        (RateLimitError(retry_after_seconds=17), 429, "rate_limited"),
        (UnavailableError(), 503, "unavailable"),
    ],
)
async def test_domain_errors_use_the_contract_envelope(
    error: DomainError, status: int, code: str
) -> None:
    app = create_app()

    @app.get("/test-error")
    async def fail() -> None:
        raise error

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        response = await client.get("/test-error")
    expected: dict[str, str | dict[str, str]] = {
        "code": code,
        "message": error.message,
        "request_id": response.headers["X-Request-ID"],
    }
    if error.details is not None:
        expected["details"] = error.details
    assert response.status_code == status
    assert response.json() == {"error": expected}
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers.get("Retry-After") == ("17" if status == 429 else None)
    assert request_id.get() is None


async def test_unexpected_error_redacts_detail_and_keeps_correlation_and_cors(
    capsys: pytest.CaptureFixture[str],
) -> None:
    origin = "https://frontend.example.test"
    app = create_app(Settings(_env_file=None, CORS_ORIGINS=[origin]))

    @app.get("/test-crash")
    async def crash() -> None:
        raise RuntimeError("synthetic private detail")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        response = await client.get("/test-crash", headers={"Origin": origin})
    correlation = response.headers["X-Request-ID"]
    assert response.status_code == 500
    assert response.headers["Access-Control-Allow-Origin"] == origin
    assert response.json() == {
        "error": {
            "code": "internal_error",
            "message": "Something went wrong. Try again.",
            "request_id": correlation,
        }
    }
    logs = capsys.readouterr().err
    assert "synthetic private detail" not in logs
    record = next(
        row
        for line in logs.splitlines()
        if (row := json.loads(line))["message"] == "unexpected_error"
    )
    assert record["request_id"] == correlation
    assert request_id.get() is None


async def test_usual_framework_errors_keep_the_request_id_and_hide_validation_input() -> None:
    app = create_app()

    @app.get("/test-typed")
    async def typed(count: int) -> int:
        return count

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        invalid = await client.get("/test-typed", params={"count": "synthetic private detail"})
        missing = await client.get("/api/v1/missing")
    assert invalid.status_code == 422
    assert invalid.json() == {
        "error": {
            "code": "validation_error",
            "message": "Check your input and try again.",
            "request_id": invalid.headers["X-Request-ID"],
        }
    }
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"
    assert missing.json()["error"]["request_id"] == missing.headers["X-Request-ID"]


async def test_trusts_only_authenticated_single_address_and_uuid() -> None:
    settings = Settings(_env_file=None)
    app = create_app(settings)

    @app.get("/test-peer")
    async def peer(address: Annotated[str | None, Depends(client_ip)]) -> str | None:
        return address

    shared_secret = settings.PROXY_SHARED_SECRET.get_secret_value()
    correlation = str(uuid4())
    peer_address = "192.0.2.1"
    forwarded = "2001:db8::42"
    transport = httpx.ASGITransport(app=app, client=(peer_address, 1234))
    async with httpx.AsyncClient(transport=transport, base_url="http://example.test") as client:
        base_headers = [("X-Forwarded-For", forwarded), ("X-Request-ID", correlation)]
        trusted = await client.get(
            "/test-peer", headers=[*base_headers, ("X-Proxy-Auth", shared_secret)]
        )
        assert trusted.json() == forwarded
        assert trusted.headers["X-Request-ID"] == correlation
        for credentials in ([], ["synthetic-wrong-value"], [shared_secret, shared_secret]):
            headers = base_headers + [("X-Proxy-Auth", value) for value in credentials]
            untrusted = await client.get("/test-peer", headers=headers)
            assert untrusted.json() == peer_address
            request_header = untrusted.headers["X-Request-ID"]
            assert request_header != correlation
            assert UUID(request_header).version == 4

        for addresses in (
            [forwarded, peer_address],
            [f"{forwarded}, {peer_address}"],
            ["fe80::1%eth0"],
        ):
            headers = [("X-Forwarded-For", address) for address in addresses]
            invalid = await client.get(
                "/test-peer", headers=[*headers, ("X-Proxy-Auth", shared_secret)]
            )
            assert invalid.json() == peer_address

        for ids in (
            [correlation, correlation],
            ["synthetic private detail"],
            ["z" * 36],
            ["00000000-0000-1000-8000-000000000000"],
        ):
            headers = [("X-Request-ID", identifier) for identifier in ids]
            invalid = await client.get(
                "/test-peer", headers=[*headers, ("X-Proxy-Auth", shared_secret)]
            )
            assert invalid.headers["X-Request-ID"] != correlation
            assert UUID(invalid.headers["X-Request-ID"]).version == 4


async def test_cors_defaults_to_no_allowed_origins() -> None:
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        response = await client.get(
            "/api/v1/health", headers={"Origin": "https://other.example.test"}
        )
    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response.headers


async def test_route_that_requires_a_pool_reports_unavailable_before_lifespan() -> None:
    app = create_app()

    @app.get("/test-transaction")
    async def reading(connection: Transaction) -> None:
        pytest.fail("The route was called without an open pool")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://example.test"
    ) as client:
        response = await client.get("/test-transaction")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"
