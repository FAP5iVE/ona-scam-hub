import pytest
from psycopg import AsyncConnection
from pydantic import SecretStr

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.exceptions import UnavailableError
from tests import database_setup


async def test_bad_dsn_fails_at_open_without_disclosing_input(
    database_settings: Settings,
) -> None:
    malformed = SecretStr(
        database_settings.DATABASE_URL.get_secret_value() + "?invalid_option=test"
    )
    database = Database(database_settings.model_copy(update={"DATABASE_URL": malformed}))
    with pytest.raises(UnavailableError) as error:
        await database.open()
    assert error.value.code == "unavailable"
    assert "invalid_option" not in str(error.value)


async def test_open_required_and_closed_pool_refuses_checkout(database_settings: Settings) -> None:
    pool = Database(database_settings)
    with pytest.raises(UnavailableError):
        async with pool.connection():
            pytest.fail("checkout before open")
    await pool.open()
    async with pool.connection() as connection:
        cursor = await connection.execute("SELECT 1")
        assert await cursor.fetchone() == (1,)
    await pool.close()
    with pytest.raises(UnavailableError):
        async with pool.connection():
            pytest.fail("checkout after close")


async def test_failure_rolls_back_writes_and_reset_keeps_the_ledger(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        database_setup, "MUTABLE_TABLES", (*database_setup.MUTABLE_TABLES, "bp02_events")
    )
    async with database.transaction() as connection:
        await connection.execute("CREATE TABLE public.bp02_events (id integer)")
        await connection.execute("INSERT INTO public.bp02_events VALUES (1)")
    try:
        with pytest.raises(RuntimeError, match="rollback"):
            async with database.transaction() as connection:
                await connection.execute("INSERT INTO public.bp02_events VALUES (2)")
                raise RuntimeError("rollback")
        async with database.transaction() as connection:
            rows = await connection.execute("SELECT id FROM public.bp02_events")
            assert await rows.fetchall() == [(1,)]
            await database_setup.reset_rows(connection)
            rows = await connection.execute("SELECT id FROM public.bp02_events")
            assert await rows.fetchall() == []
            ledger = await connection.execute("SELECT min(version) FROM public.schema_migrations")
            assert await ledger.fetchone() == (1,)
    finally:
        async with database.transaction() as connection:
            await connection.execute("DROP TABLE public.bp02_events")


async def _context(connection: AsyncConnection):
    cursor = await connection.execute(
        """
        SELECT nullif(current_setting('app.actor_id', true), ''),
               nullif(current_setting('app.request_id', true), '')
        """
    )
    return await cursor.fetchone()


@pytest.mark.parametrize("actor_id", [None, 42])
async def test_audit_context_ends_with_transaction(
    database_settings: Settings, actor_id: int | None
) -> None:
    pool = Database(database_settings.model_copy(update={"DB_POOL_MAX": 1}))
    await pool.open()
    try:
        async with pool.transaction() as connection:
            pid = connection.info.backend_pid
            await set_session_context(connection, actor_id=actor_id, request_id="request-test")
            assert await _context(connection) == (
                None if actor_id is None else str(actor_id),
                "request-test",
            )
        async with pool.connection() as connection:
            assert connection.info.backend_pid == pid
            with pytest.raises(RuntimeError, match="active transaction"):
                await set_session_context(connection, actor_id=actor_id, request_id="outside")
            assert await _context(connection) == (None, None)
    finally:
        await pool.close()


async def test_checkout_replaces_a_dead_connection(database_settings: Settings) -> None:
    pool = Database(database_settings.model_copy(update={"DB_POOL_MAX": 1}))
    await pool.open()
    try:
        async with pool.connection() as connection:
            pid = connection.info.backend_pid
        # The session dies while idle, as it can during database autosuspend.
        await connection.close()
        async with pool.connection() as replacement:
            assert replacement.info.backend_pid != pid
            assert not replacement.closed
    finally:
        await pool.close()
