import httpx
import pytest
from pydantic import SecretStr
from starlette.types import Message

from app.api.deps import Transaction
from app.config import Settings
from app.exceptions import ConflictError, UnavailableError
from app.main import create_app

pytestmark = pytest.mark.usefixtures("isolated_logging")


async def test_startup_pool_failure_keeps_app_state_unavailable(
    database_settings: Settings,
) -> None:
    settings = database_settings.model_copy(
        update={"DATABASE_URL": SecretStr("postgresql://127.0.0.1/unused?invalid_option=test")}
    )
    app = create_app(settings)
    messages: list[Message] = []

    async def receive() -> Message:
        return {"type": "lifespan.startup"}

    async def send(message: Message) -> None:
        messages.append(message)

    with pytest.raises(UnavailableError):
        await app({"type": "lifespan"}, receive, send)
    assert [message["type"] for message in messages] == ["lifespan.startup.failed"]
    assert app.state.database is None


async def test_request_transactions_share_audit_id_and_commit_before_responding(
    database_settings: Settings,
) -> None:
    app = create_app(database_settings)

    @app.post("/test-transaction/{probe_id}")
    async def write(probe_id: int, connection: Transaction) -> str:
        context = await connection.execute(
            "SELECT current_setting('app.request_id'), current_setting('app.actor_id')"
        )
        audit = await context.fetchone()
        assert audit is not None and audit[1] == ""
        await connection.execute("INSERT INTO public.bp04_probe VALUES (%(id)s)", {"id": probe_id})
        if probe_id == 2:
            raise ConflictError()
        return audit[0]

    async with app.router.lifespan_context(app):
        pool = app.state.database
        async with pool.transaction() as connection:
            await connection.execute(
                """
                CREATE TABLE public.bp04_probe (
                    id integer PRIMARY KEY DEFERRABLE INITIALLY DEFERRED
                )
                """
            )
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://example.test"
            ) as client:
                success = await client.post("/test-transaction/1")
                rollback = await client.post("/test-transaction/2")
                failed_commit = await client.post("/test-transaction/1")

            assert success.status_code == 200
            assert success.json() == success.headers["X-Request-ID"]
            assert rollback.status_code == 409
            assert failed_commit.status_code == 500
            async with pool.transaction() as connection:
                cursor = await connection.execute("SELECT id FROM public.bp04_probe")
                assert await cursor.fetchall() == [(1,)]
        finally:
            async with pool.transaction() as connection:
                await connection.execute("DROP TABLE public.bp04_probe")

    assert app.state.database is None
    with pytest.raises(UnavailableError):
        async with pool.connection():
            pytest.fail("The lifespan left an open pool")
