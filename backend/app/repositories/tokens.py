from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from psycopg import AsyncConnection

from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class RefreshRecord:
    id: int
    user_id: int
    family_id: UUID
    expires_at: datetime
    rotated_at: datetime | None
    revoked_at: datetime | None


class TokensRepository(BaseRepository[RefreshRecord]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, RefreshRecord)

    async def issue(
        self,
        user_id: int,
        family_id: UUID,
        digest: bytes,
        issued_at: datetime,
        expires_at: datetime,
    ) -> RefreshRecord:
        return await self.execute_returning(
            """
            INSERT INTO public.refresh_tokens
                (user_id, family_id, token_hash, issued_at, expires_at)
            VALUES (%(user_id)s, %(family_id)s, %(digest)s, %(issued_at)s, %(expires_at)s)
            RETURNING id, user_id, family_id, expires_at, rotated_at, revoked_at
            """,
            {
                "user_id": user_id,
                "family_id": family_id,
                "digest": digest,
                "issued_at": issued_at,
                "expires_at": expires_at,
            },
        )

    async def lock_by_digest(self, digest: bytes, user_id: int) -> RefreshRecord | None:
        # Every family operation locks the first token before examining mutable token state.
        async with self._connection.cursor() as cursor:
            await cursor.execute(
                """
                SELECT id FROM public.refresh_tokens
                WHERE family_id = (
                    SELECT family_id FROM public.refresh_tokens
                    WHERE token_hash = %(digest)s AND user_id = %(user_id)s
                )
                ORDER BY id
                LIMIT 1
                FOR UPDATE
                """,
                {"digest": digest, "user_id": user_id},
            )
            if await cursor.fetchone() is None:
                return None
        # Read a new snapshot once the lock is held, since another rotation may have committed.
        return await self.fetch_one(
            """
            SELECT id, user_id, family_id, expires_at, rotated_at, revoked_at
            FROM public.refresh_tokens
            WHERE token_hash = %(digest)s AND user_id = %(user_id)s
            FOR UPDATE
            """,
            {"digest": digest, "user_id": user_id},
        )

    async def mark_rotated(self, old_id: int, replacement_id: int, at: datetime) -> None:
        await self.execute_returning(
            """
            UPDATE public.refresh_tokens SET rotated_at = %(at)s, replacement_id = %(replacement)s
            WHERE id = %(id)s
            RETURNING id, user_id, family_id, expires_at, rotated_at, revoked_at
            """,
            {"id": old_id, "replacement": replacement_id, "at": at},
        )

    async def revoke_family(self, family_id: UUID, at: datetime) -> None:
        await self._connection.execute(
            """
            UPDATE public.refresh_tokens SET revoked_at = %(at)s
            WHERE family_id = %(family_id)s AND revoked_at IS NULL
            """,
            {"family_id": family_id, "at": at},
        )
