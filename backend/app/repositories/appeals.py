from dataclasses import dataclass
from datetime import datetime

from psycopg import AsyncConnection

from app.exceptions import ConflictError
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class AppealRow:
    id: int
    identifier_id: int
    claimant_id: int
    status: str
    created_at: datetime


class AppealsRepository(BaseRepository[AppealRow]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, AppealRow)

    async def has_recent_rejection(self, identifier_id: int) -> bool:
        cursor = await self._connection.execute(
            """
            SELECT EXISTS (
                SELECT 1 FROM public.appeals
                WHERE identifier_id = %(id)s AND status = 'rejected'
                    AND reviewed_at + make_interval(
                        days => public._status_setting('appeal_cooldown_days')) > clock_timestamp()
            )
            """,
            {"id": identifier_id},
        )
        row = await cursor.fetchone()
        assert row is not None
        return bool(row[0])

    async def create(
        self, identifier_id: int, claim_id: int, claimant_id: int, prior_status: str, reason: str
    ) -> AppealRow:
        row = await self.fetch_one(
            """
            INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
            VALUES (%(identifier)s, %(claim)s, %(claimant)s, %(prior)s, %(reason)s)
            ON CONFLICT (identifier_id) WHERE status = 'open' DO NOTHING
            RETURNING id, identifier_id, claimant_id, status, created_at
            """,
            {
                "identifier": identifier_id,
                "claim": claim_id,
                "claimant": claimant_id,
                "prior": prior_status,
                "reason": reason,
            },
        )
        if row is None:
            raise ConflictError(code="appeal_open")
        return row

    async def get(self, appeal_id: int) -> AppealRow | None:
        return await self.fetch_one(
            """
            SELECT id, identifier_id, claimant_id, status, created_at
            FROM public.appeals WHERE id = %(id)s
            """,
            {"id": appeal_id},
        )

    async def list_by_claimant(
        self, claimant_id: int, limit: int, before: tuple[datetime, int] | None
    ) -> list[AppealRow]:
        timestamp, row_id = before if before is not None else (None, None)
        return await self.fetch_all(
            """
            SELECT id, identifier_id, claimant_id, status, created_at
            FROM public.appeals WHERE claimant_id = %(claimant)s
                AND (%(timestamp)s::timestamptz IS NULL
                    OR (created_at, id) < (%(timestamp)s, %(id)s))
            ORDER BY created_at DESC, id DESC LIMIT %(limit)s
            """,
            {"claimant": claimant_id, "timestamp": timestamp, "id": row_id, "limit": limit},
        )

    async def withdraw(self, appeal_id: int, claimant_id: int) -> None:
        row = await self.fetch_one(
            """
            UPDATE public.appeals SET status = 'withdrawn', claimed_by = NULL,
                claimed_at = NULL, claim_expires_at = NULL
            WHERE id = %(id)s AND claimant_id = %(claimant)s AND status = 'open'
            RETURNING id, identifier_id, claimant_id, status, created_at
            """,
            {"id": appeal_id, "claimant": claimant_id},
        )
        if row is None:
            raise ConflictError()
