from datetime import datetime

from psycopg import AsyncConnection

from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.models import Flag, Identifier, PublicIdentifier
from app.exceptions import BusinessRuleError, NotFoundError
from app.repositories.base import BaseRepository

_SELECT_FULL = """
SELECT id, type, normalized_value, lookup_key, status, cycle, report_count, anomaly_hold,
    last_flagged_at, status_changed_at, locked_by, locked_at, created_at, updated_at
FROM public.identifiers
WHERE id = %(id)s OR lookup_key = %(key)s
"""


class IdentifiersRepository(BaseRepository[Identifier]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, Identifier)
        self._public = BaseRepository(connection, PublicIdentifier)
        self._flags = BaseRepository(connection, Flag)

    async def get_by_lookup_key(self, key: bytes) -> PublicIdentifier | None:
        return await self._public.fetch_one(
            """
            SELECT projection.identifier_id, projection.status, projection.report_count,
                projection.tags, projection.last_flagged_at
            FROM public.identifiers AS identifier
            JOIN public.public_lookup_status AS projection ON projection.identifier_id =
                identifier.id
            WHERE identifier.lookup_key = %(key)s
            """,
            {"key": key},
        )

    async def find_expired_hold(self, key: bytes) -> int | None:
        cursor = await self._connection.execute(
            """
            SELECT id FROM public.identifiers
            WHERE lookup_key = %(key)s AND anomaly_hold AND NOT public.anomaly_hold_applies(id)
            """,
            {"key": key},
        )
        row = await cursor.fetchone()
        return int(row[0]) if row is not None else None

    async def get_full_by_id(self, identifier_id: int) -> Identifier | None:
        return await self.fetch_one(_SELECT_FULL, {"id": identifier_id, "key": None})

    async def lock_by_id(self, identifier_id: int) -> Identifier:
        return await self.execute_returning(
            """
            SELECT id, type, normalized_value, lookup_key, status, cycle, report_count,
                anomaly_hold,
                last_flagged_at, status_changed_at, locked_by, locked_at, created_at, updated_at
            FROM public.identifiers WHERE id = %(id)s FOR UPDATE
            """,
            {"id": identifier_id},
        )

    async def mark_delisted(self, identifier_id: int) -> None:
        cursor = await self._connection.execute(
            """
            UPDATE public.identifiers AS subject
            SET status = 'DELISTED', status_changed_at = clock_timestamp(),
                locked_by = NULL, locked_at = NULL
            WHERE subject.id = %(id)s AND subject.status = 'UNDER_APPEAL'
                AND (
                    SELECT appeal.status FROM public.appeals AS appeal
                    WHERE appeal.identifier_id = subject.id
                    ORDER BY appeal.created_at DESC, appeal.id DESC LIMIT 1
                ) = 'accepted'
                AND NOT EXISTS (
                    SELECT 1 FROM public.appeals AS appeal
                    WHERE appeal.identifier_id = subject.id AND appeal.status = 'open'
                )
                AND NOT EXISTS (
                    SELECT 1 FROM public.reports AS report
                    WHERE report.identifier_id = subject.id AND report.cycle = subject.cycle
                        AND report.status IN ('open', 'accepted')
                )
            RETURNING subject.id
            """,
            {"id": identifier_id},
        )
        if await cursor.fetchone() is None:
            raise BusinessRuleError()

    async def masks(self, identifier_ids: list[int]) -> dict[int, str]:
        cursor = await self._connection.execute(
            """
            SELECT id, public.mask_identifier(type, normalized_value) FROM public.identifiers
            WHERE id = ANY(%(ids)s)
            """,
            {"ids": identifier_ids},
        )
        return dict(await cursor.fetchall())

    async def get_or_create(self, kind: IdentifierType, canonical: str, key: bytes) -> Identifier:
        inserted = await self.fetch_one(
            """
            INSERT INTO public.identifiers (type, normalized_value, lookup_key)
            VALUES (%(kind)s, %(canonical)s, %(key)s)
            ON CONFLICT (lookup_key) DO NOTHING
            RETURNING id, type, normalized_value, lookup_key, status, cycle, report_count,
                anomaly_hold,
                last_flagged_at, status_changed_at, locked_by, locked_at, created_at, updated_at
            """,
            {"kind": kind, "canonical": canonical, "key": key},
        )
        if inserted is not None:
            return inserted
        # Read in a new snapshot after a concurrent insert wins the unique-key race.
        existing = await self.fetch_one(_SELECT_FULL, {"id": None, "key": key})
        if existing is None:
            raise NotFoundError()
        return existing

    async def set_status_fields(
        self,
        identifier_id: int,
        *,
        status: IdentifierStatus,
        cycle: int,
        report_count: int,
        anomaly_hold: bool,
        status_changed_at: datetime,
        last_flagged_at: datetime | None,
    ) -> Identifier:
        return await self.execute_returning(
            """
            UPDATE public.identifiers SET status = %(status)s, cycle = %(cycle)s,
                report_count = %(count)s, anomaly_hold = %(hold)s,
                status_changed_at = %(changed)s, last_flagged_at = %(flagged)s
            WHERE id = %(id)s
            RETURNING id, type, normalized_value, lookup_key, status, cycle, report_count,
                anomaly_hold,
                last_flagged_at, status_changed_at, locked_by, locked_at, created_at, updated_at
            """,
            {
                "status": status,
                "cycle": cycle,
                "count": report_count,
                "hold": anomaly_hold,
                "changed": status_changed_at,
                "flagged": last_flagged_at,
                "id": identifier_id,
            },
        )

    async def list_feed_masked(
        self, limit: int, before: tuple[datetime, int] | None = None
    ) -> list[Flag]:
        timestamp, identifier_id = before if before is not None else (None, None)
        return await self._flags.fetch_all(
            """
            SELECT identifier_id, masked_identifier, type, status, report_count, tags,
                last_flagged_at
            FROM public.public_recent_flags
            WHERE %(timestamp)s::timestamptz IS NULL
                OR (last_flagged_at, identifier_id) < (%(timestamp)s, %(id)s)
            ORDER BY last_flagged_at DESC, identifier_id DESC
            LIMIT %(limit)s
            """,
            {"timestamp": timestamp, "id": identifier_id, "limit": limit},
        )
