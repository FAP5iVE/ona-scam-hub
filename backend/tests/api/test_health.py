import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import psycopg
import psycopg_pool
import pytest
from psycopg.errors import InsufficientPrivilege, UndefinedColumn

from app.config import Settings
from app.db.database import Database
from app.logging_config import request_id
from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings", "isolated_logging")


async def test_health_stays_live_without_a_pool(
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
        readiness = await client.get("/api/v1/ready")

    assert first.status_code == second.status_code == 200
    assert (
        first.json()
        == second.json()
        == {
            "status": "ok",
            "database": "down",
            "migration_version": None,
        }
    )
    assert readiness.status_code == 503
    assert readiness.json()["error"]["code"] == "unavailable"
    assert readiness.json()["error"]["request_id"] == readiness.headers["X-Request-ID"]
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


async def test_unreachable_database_does_not_prevent_liveness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.api.routers.health._PROBE_TIMEOUT_SECONDS", 0.01)
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://example.test") as client,
    ):
        liveness = await client.get("/api/v1/health")
        readiness = await client.get("/api/v1/ready")

    assert liveness.status_code == 200
    assert liveness.json() == {"status": "ok", "database": "down", "migration_version": None}
    assert readiness.status_code == 503
    assert readiness.json()["error"]["code"] == "unavailable"


async def test_health_and_readiness_report_applied_schema(database_settings: Settings) -> None:
    app = create_app(database_settings)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://example.test") as client,
    ):
        pool = app.state.database
        async with pool.connection() as connection:
            ledger = await connection.execute("SELECT max(version) FROM public.schema_migrations")
            (version,) = await ledger.fetchone()

        liveness = await client.get("/api/v1/health")
        readiness = await client.get("/api/v1/ready")
        assert liveness.status_code == 200
        assert liveness.json() == {"status": "ok", "database": "up", "migration_version": version}
        assert readiness.status_code == 200
        assert readiness.json() == {"status": "ready"}

        async with pool.connection() as connection:
            await connection.execute(
                "ALTER TABLE public.schema_migrations RENAME TO health_test_ledger"
            )
        try:
            liveness = await client.get("/api/v1/health")
            readiness = await client.get("/api/v1/ready")
            assert liveness.status_code == 200
            assert liveness.json() == {"status": "ok", "database": "up", "migration_version": None}
            assert readiness.status_code == 503
        finally:
            async with pool.connection() as connection:
                await connection.execute(
                    "ALTER TABLE public.health_test_ledger RENAME TO schema_migrations"
                )

        await pool.close()
        liveness = await client.get("/api/v1/health")
        readiness = await client.get("/api/v1/ready")
        assert liveness.status_code == 200
        assert liveness.json() == {"status": "ok", "database": "down", "migration_version": None}
        assert readiness.status_code == 503


@pytest.mark.parametrize("probe_error", [InsufficientPrivilege, UndefinedColumn])
async def test_unusable_migration_ledger_preserves_liveness(
    monkeypatch: pytest.MonkeyPatch, probe_error: type[Exception]
) -> None:
    @asynccontextmanager
    async def broken_connection(database: Database) -> AsyncIterator[AsyncMock]:
        yield AsyncMock(execute=AsyncMock(side_effect=probe_error("private database detail")))

    monkeypatch.setattr(Database, "connection", broken_connection)
    settings = Settings(_env_file=None)
    app = create_app(settings)
    app.state.database = Database(settings)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://example.test") as client:
        liveness = await client.get("/api/v1/health")
        readiness = await client.get("/api/v1/ready")

    assert liveness.status_code == 200
    assert liveness.json() == {"status": "ok", "database": "down", "migration_version": None}
    assert readiness.status_code == 503
    assert readiness.json()["error"]["code"] == "unavailable"
    assert "private database detail" not in readiness.text
