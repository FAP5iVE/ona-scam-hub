import asyncio
import json
import logging
from secrets import token_hex

import httpx
import pytest

from app.config import Settings
from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings", "isolated_logging")


async def test_concurrent_request_logs_contain_correlation_but_no_payload(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(Settings(_env_file=None, LOG_LEVEL="DEBUG"))
    logger = logging.getLogger(__name__)

    @app.post("/test-private-request")
    async def private_request(payload: dict[str, str]) -> None:
        logger.warning("request payload %r", payload)
        raise RuntimeError(repr(payload))

    marker = token_hex(8)
    payload = {
        "password": f"synthetic-password-{marker}",
        "token": f"synthetic-token-{marker}",
        "otp": "519284",
        "identifier": "case019@example.test",
        "description": f"synthetic report description {marker}",
    }
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://example.test") as client:
        failed, health = await asyncio.gather(
            asyncio.gather(
                *(client.post("/test-private-request", json=payload) for _ in range(20))
            ),
            asyncio.gather(*(client.get("/api/v1/health") for _ in range(5))),
        )

    for response in failed:
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "internal_error"
        assert all(value not in response.text for value in payload.values())

    captured = capsys.readouterr()
    assert all(value not in captured.out + captured.err for value in payload.values())
    assert "Traceback" not in captured.err
    request_ids = {response.headers["X-Request-ID"] for response in failed}
    health_ids = {response.headers["X-Request-ID"] for response in health}
    records = [json.loads(line) for line in captured.err.splitlines()]
    assert len(request_ids | health_ids) == len(failed) + len(health)
    assert {
        row["request_id"] for row in records if row["message"] == "unexpected_error"
    } == request_ids
    assert {
        (row["request_id"], row["http_status"], row["error_code"])
        for row in records
        if row["message"] == "request_failed"
    } == {(identifier, 500, "internal_error") for identifier in request_ids}
    assert {
        (row["request_id"], row["database"], row["migration_version"])
        for row in records
        if row["message"] == "health_checked"
    } == {(identifier, "down", None) for identifier in health_ids}
