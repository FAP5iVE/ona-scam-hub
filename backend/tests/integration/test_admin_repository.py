import pytest
from psycopg import AsyncConnection

from app.db.database import Database
from app.db.session_context import set_session_context
from app.domain.enums import UserRole
from app.exceptions import NotFoundError
from app.repositories.audit import AuditRepository
from app.repositories.users import UsersRepository


async def _insert_user(connection: AsyncConnection, suffix: int, *, active: bool) -> int:
    cursor = await connection.execute(
        """
        INSERT INTO public.users (role, phone_normalized, password_hash, is_active)
        VALUES ('admin', %(phone)s, 'synthetic encoded credential', %(active)s)
        RETURNING id
        """,
        {"phone": f"+265000000{suffix:03d}", "active": active},
    )
    row = await cursor.fetchone()
    assert row is not None
    return int(row[0])


async def test_role_lock_count_and_mutation_rollback_preserve_audit_atomicity(
    database: Database,
) -> None:
    async with database.transaction() as connection:
        admin = await _insert_user(connection, 625, active=True)
        await _insert_user(connection, 626, active=False)
        users = UsersRepository(connection)
        await users.lock_role_changes()
        assert await users.active_admin_count() == 1

    with pytest.raises(RuntimeError, match="synthetic rollback"):
        async with database.transaction() as connection:
            await set_session_context(
                connection, actor_id=admin, request_id="synthetic-role-rollback"
            )
            users = UsersRepository(connection)
            await users.lock_role_changes()
            assert (await users.change_role(admin, UserRole.REPORTER)).role == "reporter"
            assert await users.active_admin_count() == 0
            raise RuntimeError("synthetic rollback")

    async with database.transaction() as connection:
        users = UsersRepository(connection)
        await users.lock_role_changes()
        assert await users.active_admin_count() == 1
        account = await users.by_id(admin)
        assert account is not None and account.role == "admin"
        assert (
            await AuditRepository(connection).list_page(
                limit=1, action="update", target_type="users", actor_id=admin
            )
            == []
        )
        with pytest.raises(NotFoundError):
            await users.change_role(2**63 - 1, UserRole.REPORTER)
