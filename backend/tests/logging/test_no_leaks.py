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
        responses = await asyncio.gather(
            *(client.post("/test-private-request", json=payload) for _ in range(20))
        )

    for response in responses:
        assert response.status_code == 500
        assert response.json()["error"]["code"] == "internal_error"
        assert all(value not in response.text for value in payload.values())

    captured = capsys.readouterr()
    assert all(value not in captured.out + captured.err for value in payload.values())
    assert "Traceback" not in captured.err
    request_ids = {response.headers["X-Request-ID"] for response in responses}
    records = [json.loads(line) for line in captured.err.splitlines()]
    assert len(request_ids) == len(responses)
    assert {
        row["request_id"] for row in records if row["message"] == "unexpected_error"
    } == request_ids
