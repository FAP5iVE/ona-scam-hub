from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from psycopg import AsyncConnection

from app.exceptions import UnavailableError
from app.repositories.base import BaseRepository

OtpClosure = Literal["consumed", "invalidated", "expired", "locked"]
OtpScope = Literal["registration", "merchant_phone", "appeal"]


@dataclass(frozen=True, slots=True)
class OtpRecord:
    id: int
    code_hash: bytes = field(repr=False)
    attempts: int
    expires_at: datetime
    closed_reason: OtpClosure | None


@dataclass(frozen=True, slots=True)
class OtpPolicy:
    ttl_seconds: int
    max_attempts: int


class OtpRepository(BaseRepository[OtpRecord]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, OtpRecord)

    async def policy(self) -> OtpPolicy:
        cursor = await self._connection.execute(
            """
            SELECT max(value) FILTER (WHERE key = 'otp_ttl_seconds'),
                   max(value) FILTER (WHERE key = 'otp_max_attempts')
            FROM public.app_settings WHERE key IN ('otp_ttl_seconds', 'otp_max_attempts')
            """
        )
        row = await cursor.fetchone()
        if row is None or None in row:
            raise UnavailableError()
        return OtpPolicy(*row)

    async def latest(
        self, user_id: int, subject_key: bytes, scope: OtpScope = "registration"
    ) -> OtpRecord | None:
        return await self.fetch_one(
            """
            SELECT id, code_hash, attempts, expires_at, closed_reason FROM public.otp_codes
            WHERE user_id = %(user_id)s AND scope = %(scope)s AND subject_key = %(subject_key)s
            ORDER BY id DESC
            LIMIT 1
            FOR UPDATE
            """,
            {"user_id": user_id, "subject_key": subject_key, "scope": scope},
        )

    async def issue(
        self,
        user_id: int,
        subject_key: bytes,
        code_hash: bytes,
        created_at: datetime,
        expires_at: datetime,
        scope: OtpScope = "registration",
    ) -> None:
        await self._connection.execute(
            """
            INSERT INTO public.otp_codes
                (user_id, scope, subject_key, code_hash, created_at, expires_at)
            VALUES (%(user_id)s, %(scope)s, %(subject_key)s, %(code_hash)s,
                    %(created_at)s, %(expires_at)s)
            """,
            {
                "user_id": user_id,
                "scope": scope,
                "subject_key": subject_key,
                "code_hash": code_hash,
                "created_at": created_at,
                "expires_at": expires_at,
            },
        )

    async def latest_subject(self, user_id: int, scope: OtpScope) -> bytes | None:
        cursor = await self._connection.execute(
            """
            SELECT subject_key FROM public.otp_codes WHERE user_id = %(user_id)s
                AND scope = %(scope)s ORDER BY id DESC LIMIT 1 FOR UPDATE
            """,
            {"user_id": user_id, "scope": scope},
        )
        row = await cursor.fetchone()
        return bytes(row[0]) if row else None

    async def invalidate_other_subjects(
        self, user_id: int, scope: OtpScope, subject_key: bytes | None, now: datetime
    ) -> None:
        await self._connection.execute(
            """
            UPDATE public.otp_codes SET closed_reason = 'invalidated', closed_at = %(now)s
            WHERE user_id = %(user_id)s AND scope = %(scope)s AND closed_at IS NULL
                AND subject_key IS DISTINCT FROM %(subject_key)s::bytea
            """,
            {"user_id": user_id, "scope": scope, "subject_key": subject_key, "now": now},
        )

    async def update_attempts(
        self, proof_id: int, attempts: int, now: datetime, closure: OtpClosure | None
    ) -> None:
        await self._connection.execute(
            """
            UPDATE public.otp_codes
            SET attempts = %(attempts)s, closed_reason = %(reason)s, closed_at = %(closed_at)s
            WHERE id = %(id)s
            """,
            {
                "id": proof_id,
                "attempts": attempts,
                "reason": closure,
                "closed_at": now if closure is not None else None,
            },
        )
