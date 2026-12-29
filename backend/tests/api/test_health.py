import json
from uuid import UUID

import httpx
import psycopg
import psycopg_pool
import pytest

from app.config import Settings
from app.logging_config import request_id
from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings", "isolated_logging")


async def test_health_never_opens_a_pool_or_queries_postgres(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse_database(*args: object, **kwargs: object) -> None:
        pytest.fail("liveness attempted database access")

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", refuse_database)
    monkeypatch.setattr(psycopg, "connect", refuse_database)
    monkeypatch.setattr(psycopg_pool.AsyncConnectionPool, "__init__", refuse_database)

    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://example.test") as client:
        first = await client.get("/api/v1/health", headers={"X-Request-ID": "untrusted"})
        assert request_id.get() is None
        second = await client.get("/api/v1/health")

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == {"status": "ok"}
    first_id = first.headers["X-Request-ID"]
    assert UUID(first_id).version == 4
    assert first_id != second.headers["X-Request-ID"]
    logs = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert [entry["request_id"] for entry in logs if entry["message"] == "health_checked"] == [
        first_id,
        second.headers["X-Request-ID"],
    ]


async def test_health_rejects_post_and_preserves_request_correlation() -> None:
    settings = Settings(_env_file=None)
    app = create_app(settings)
    assert app.state.settings is settings
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://example.test") as client:
        response = await client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {
        "error": {
            "code": "method_not_allowed",
            "message": "Method not allowed.",
            "request_id": response.headers["X-Request-ID"],
        }
    }
    assert request_id.get() is None
