from dataclasses import dataclass

import pytest

from app.db.database import Database
from app.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.repositories.base import BaseRepository


@dataclass(frozen=True)
class Setting:
    key: str
    value: int


async def test_named_parameters_map_one_or_many_rows_without_committing(database: Database) -> None:
    async with database.transaction() as connection, connection.transaction(force_rollback=True):
        repository = BaseRepository(connection, Setting)
        probe = Setting("repository_probe", 7)
        params = {"key": probe.key, "value": probe.value}
        inserted = await repository.execute_returning(
            """
            INSERT INTO public.app_settings (key, value, description)
            VALUES (%(key)s, %(value)s, 'Synthetic repository check') RETURNING key, value
            """,
            params,
        )
        assert inserted == probe
        query = "SELECT key, value FROM public.app_settings WHERE key = %(key)s"
        assert await repository.fetch_one(query, {"key": probe.key}) == probe
        assert await repository.fetch_all(query, {"key": probe.key}) == [probe]
        assert await repository.fetch_one(query, {"key": "absent"}) is None
        assert await repository.fetch_all(query, {"key": "absent"}) == []
        with pytest.raises(NotFoundError):
            await repository.execute_returning(
                "DELETE FROM public.app_settings WHERE key = %(key)s RETURNING key, value",
                {"key": "absent"},
            )
    async with database.connection() as connection:
        assert (
            await BaseRepository(connection, Setting).fetch_one(query, {"key": probe.key}) is None
        )


async def test_duplicate_settings_raise_conflict_without_driver_details(database: Database) -> None:
    with pytest.raises(ConflictError) as error:
        async with database.transaction() as connection:
            repository = BaseRepository(connection, Setting)
            await repository.execute_returning(
                """
                INSERT INTO public.app_settings (key, value, description)
                VALUES (%(key)s, 1, 'Synthetic duplicate') RETURNING key, value
                """,
                {"key": "otp_max_attempts"},
            )
    assert error.value.code == "conflict"
    assert "otp_max_attempts" not in str(error.value)


async def test_check_violation_raises_validation_error(database: Database) -> None:
    with pytest.raises(ValidationDomainError):
        async with database.transaction() as connection:
            await BaseRepository(connection, Setting).fetch_all(
                """
                UPDATE public.app_settings SET value = 0 WHERE key = %(key)s
                RETURNING key, value
                """,
                {"key": "otp_max_attempts"},
            )


@pytest.mark.parametrize("failure", [ConflictError, NotFoundError])
async def test_foreign_key_violation_uses_repository_context(
    database: Database, failure: type[ConflictError | NotFoundError]
) -> None:
    with pytest.raises(failure):
        async with database.transaction() as connection:
            await connection.execute(
                "CREATE TEMP TABLE parent_keys (key text PRIMARY KEY) ON COMMIT DROP"
            )
            await connection.execute(
                "CREATE TEMP TABLE child_keys (key text REFERENCES parent_keys(key) "
                "ON DELETE RESTRICT) ON COMMIT DROP"
            )
            repository = BaseRepository(connection, Setting, foreign_key_error=failure)
            await repository.fetch_one(
                "INSERT INTO child_keys VALUES (%(key)s) RETURNING key, 1 AS value",
                {"key": "absent"},
            )
