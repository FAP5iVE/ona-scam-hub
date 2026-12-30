from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import AsyncConnection, OperationalError, ProgrammingError
from psycopg.conninfo import conninfo_to_dict
from psycopg.errors import InsufficientPrivilege, UndefinedColumn, UndefinedTable
from psycopg_pool import AsyncConnectionPool

from app.config import Settings
from app.exceptions import UnavailableError

_ACQUIRE_SECONDS = 30


class Database:
    def __init__(self, settings: Settings) -> None:
        self._dsn = settings.DATABASE_URL
        self._pool: AsyncConnectionPool[AsyncConnection] = AsyncConnectionPool(
            conninfo=self._dsn.get_secret_value(),
            min_size=1,
            max_size=settings.DB_POOL_MAX,
            open=False,
            timeout=_ACQUIRE_SECONDS,
            kwargs={"connect_timeout": 15},
            check=AsyncConnectionPool.check_connection,
        )

    async def open(self, *, wait: bool = True) -> None:
        try:
            # Reject unsupported libpq options before the background workers begin retrying.
            conninfo_to_dict(self._dsn.get_secret_value())
            await self._pool.open(wait=wait, timeout=_ACQUIRE_SECONDS)
        except (ProgrammingError, OperationalError):
            await self.close()
            raise UnavailableError() from None

    async def close(self) -> None:
        await self._pool.close()

    async def migration_version(self) -> int | None:
        try:
            async with self.connection() as connection:
                cursor = await connection.execute(
                    "SELECT max(version) FROM public.schema_migrations"
                )
                row = await cursor.fetchone()
        except UndefinedTable:
            return None
        except (InsufficientPrivilege, UndefinedColumn):
            raise UnavailableError() from None
        return None if row is None else row[0]

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[AsyncConnection]:
        try:
            async with self._pool.connection() as connection:
                yield connection
        except OperationalError:
            raise UnavailableError() from None

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncConnection]:
        async with self.connection() as connection, connection.transaction():
            yield connection
