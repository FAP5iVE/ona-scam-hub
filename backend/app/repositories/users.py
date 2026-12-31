from dataclasses import dataclass, field

from psycopg import AsyncConnection

from app.domain.enums import UserRole
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class Account:
    id: int
    role: str
    phone_verified: bool
    is_active: bool
    phone_normalized: str | None = field(repr=False)
    password_hash: str | None = field(repr=False)


class UsersRepository(BaseRepository[Account]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, Account)

    async def register(self, phone: str, password_hash: str) -> Account | None:
        return await self.fetch_one(
            """
            INSERT INTO public.users (phone_normalized, password_hash)
            VALUES (%(phone)s, %(password_hash)s)
            ON CONFLICT (phone_normalized) WHERE phone_normalized IS NOT NULL DO NOTHING
            RETURNING id, role, phone_verified_at IS NOT NULL AS phone_verified,
                      is_active, phone_normalized, password_hash
            """,
            {"phone": phone, "password_hash": password_hash},
        )

    async def by_phone(self, phone: str) -> Account | None:
        return await self.fetch_one(
            """
            SELECT id, role, phone_verified_at IS NOT NULL AS phone_verified,
                   is_active, phone_normalized, password_hash
            FROM public.users WHERE phone_normalized = %(phone)s
            """,
            {"phone": phone},
        )

    async def by_id(self, user_id: int) -> Account | None:
        return await self.fetch_one(
            """
            SELECT id, role, phone_verified_at IS NOT NULL AS phone_verified,
                   is_active, phone_normalized, password_hash
            FROM public.users WHERE id = %(id)s
            """,
            {"id": user_id},
        )

    async def lock_by_id(self, user_id: int) -> Account | None:
        return await self.fetch_one(
            """
            SELECT id, role, phone_verified_at IS NOT NULL AS phone_verified,
                   is_active, phone_normalized, password_hash
            FROM public.users WHERE id = %(id)s
            FOR NO KEY UPDATE
            """,
            {"id": user_id},
        )

    async def lock_by_phone(self, phone: str) -> Account | None:
        return await self.fetch_one(
            """
            SELECT id, role, phone_verified_at IS NOT NULL AS phone_verified,
                   is_active, phone_normalized, password_hash
            FROM public.users WHERE phone_normalized = %(phone)s
            FOR NO KEY UPDATE
            """,
            {"phone": phone},
        )

    async def verify_phone(self, user_id: int) -> Account:
        return await self.execute_returning(
            """
            UPDATE public.users
            SET phone_verified_at = COALESCE(phone_verified_at, clock_timestamp())
            WHERE id = %(id)s
            RETURNING id, role, phone_verified_at IS NOT NULL AS phone_verified,
                      is_active, phone_normalized, password_hash
            """,
            {"id": user_id},
        )

    async def replace_password_hash(self, user_id: int, password_hash: str) -> None:
        await self.execute_returning(
            """
            UPDATE public.users SET password_hash = %(password_hash)s
            WHERE id = %(id)s
            RETURNING id, role, phone_verified_at IS NOT NULL AS phone_verified,
                      is_active, phone_normalized, password_hash
            """,
            {"id": user_id, "password_hash": password_hash},
        )

    async def lock_role_changes(self) -> None:
        # All role mutations take the same lock before locking individual user rows.
        await self._connection.execute(
            "SELECT pg_advisory_xact_lock(%(namespace)s, %(resource)s)",
            {"namespace": int.from_bytes(b"ona", "big"), "resource": 1},
        )

    async def active_admin_count(self) -> int:
        cursor = await self._connection.execute(
            "SELECT count(*) FROM public.users WHERE role = %(role)s AND is_active",
            {"role": UserRole.ADMIN},
        )
        row = await cursor.fetchone()
        assert row is not None
        return int(row[0])

    async def change_role(self, user_id: int, role: UserRole) -> Account:
        return await self.execute_returning(
            """
            UPDATE public.users SET role = %(role)s
            WHERE id = %(id)s
            RETURNING id, role, phone_verified_at IS NOT NULL AS phone_verified,
                      is_active, phone_normalized, password_hash
            """,
            {"id": user_id, "role": role},
        )
