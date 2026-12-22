from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from psycopg import AsyncConnection, AsyncCursor
from psycopg.abc import QueryNoTemplate
from psycopg.errors import CheckViolation, ForeignKeyViolation, UniqueViolation
from psycopg.rows import class_row

from app.exceptions import ConflictError, NotFoundError, ValidationDomainError


class BaseRepository[T]:
    """The caller owns the transaction, including rollback after a constraint failure."""

    def __init__(
        self,
        connection: AsyncConnection,
        row_type: type[T],
        *,
        foreign_key_error: type[NotFoundError | ConflictError] = NotFoundError,
    ) -> None:
        self._connection = connection
        self._factory = class_row(row_type)
        self._foreign_key_error = foreign_key_error

    @asynccontextmanager
    async def _query(
        self, query: QueryNoTemplate, params: Mapping[str, object] | None
    ) -> AsyncIterator[AsyncCursor[T]]:
        try:
            async with self._connection.cursor(row_factory=self._factory) as cursor:
                await cursor.execute(query, params)
                yield cursor
        except UniqueViolation:
            raise ConflictError() from None
        except ForeignKeyViolation:
            raise self._foreign_key_error() from None
        except CheckViolation:
            raise ValidationDomainError() from None

    async def fetch_one(
        self, query: QueryNoTemplate, params: Mapping[str, object] | None = None
    ) -> T | None:
        async with self._query(query, params) as cursor:
            return await cursor.fetchone()

    async def fetch_all(
        self, query: QueryNoTemplate, params: Mapping[str, object] | None = None
    ) -> list[T]:
        async with self._query(query, params) as cursor:
            return await cursor.fetchall()

    async def execute_returning(
        self, query: QueryNoTemplate, params: Mapping[str, object] | None = None
    ) -> T:
        """Run a single-row mutation, raising NotFoundError when no row matched."""
        row = await self.fetch_one(query, params)
        if row is None:
            raise NotFoundError()
        return row
