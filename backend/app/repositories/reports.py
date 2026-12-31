from collections.abc import Sequence
from datetime import datetime

from psycopg import AsyncConnection

from app.domain.models import Report
from app.exceptions import ConflictError, ValidationDomainError
from app.repositories.base import BaseRepository


class ReportsRepository(BaseRepository[Report]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, Report)

    async def create_with_tags(
        self,
        *,
        reporter_id: int,
        identifier_id: int,
        cycle: int,
        channel: str,
        tag_ids: Sequence[int],
        brand_id: int | None = None,
        description: str | None = None,
    ) -> Report:
        if not tag_ids or len(tag_ids) != len(set(tag_ids)):
            raise ValidationDomainError(details={"field": "tag_ids"})
        async with self._connection.transaction():
            report = await self.fetch_one(
                """
                INSERT INTO public.reports (reporter_id, identifier_id, cycle, channel,
                    brand_id, description)
                VALUES (%(reporter)s, %(identifier)s, %(cycle)s, %(channel)s, %(brand)s,
                    %(description)s)
                ON CONFLICT (identifier_id, cycle, reporter_id) WHERE status IN ('open', 'accepted')
                    DO NOTHING
                RETURNING id, reporter_id, identifier_id, cycle, brand_id, channel,
                    description, status, created_at
                """,
                {
                    "reporter": reporter_id,
                    "identifier": identifier_id,
                    "cycle": cycle,
                    "channel": channel,
                    "brand": brand_id,
                    "description": description,
                },
            )
            if report is None:
                raise ConflictError(code="duplicate_report")
            async with self._query(
                """
                INSERT INTO public.report_tags (report_id, tag_id)
                SELECT %(report)s, tag_id FROM unnest(%(tags)s::bigint[]) AS tag_id
                """,
                {"report": report.id, "tags": list(tag_ids)},
            ):
                pass
            return report

    async def get(self, report_id: int) -> Report | None:
        return await self.fetch_one(
            """
            SELECT id, reporter_id, identifier_id, cycle, brand_id, channel, description,
                status, created_at
            FROM public.reports WHERE id = %(id)s
            """,
            {"id": report_id},
        )

    async def list_by_reporter(
        self, reporter_id: int, limit: int, before: tuple[datetime, int] | None = None
    ) -> list[Report]:
        timestamp, report_id = before if before is not None else (None, None)
        return await self.fetch_all(
            """
            SELECT id, reporter_id, identifier_id, cycle, brand_id, channel, description,
                status, created_at
            FROM public.reports WHERE reporter_id = %(reporter)s
                AND (%(timestamp)s::timestamptz IS NULL OR (created_at, id) <
                    (%(timestamp)s, %(id)s))
            ORDER BY created_at DESC, id DESC LIMIT %(limit)s
            """,
            {"reporter": reporter_id, "timestamp": timestamp, "id": report_id, "limit": limit},
        )

    async def retract(self, report_id: int, reporter_id: int) -> Report | None:
        return await self.fetch_one(
            """
            UPDATE public.reports SET status = 'retracted', claimed_by = NULL,
                claimed_at = NULL, claim_expires_at = NULL
            WHERE id = %(id)s AND reporter_id = %(reporter)s
                AND status IN ('open', 'accepted')
            RETURNING id, reporter_id, identifier_id, cycle, brand_id, channel,
                description, status, created_at
            """,
            {"id": report_id, "reporter": reporter_id},
        )

    async def list_counting_for_identifier(self, identifier_id: int) -> list[Report]:
        return await self.fetch_all(
            """
            SELECT report.id, report.reporter_id, report.identifier_id, report.cycle,
                report.brand_id,
                report.channel, report.description, report.status, report.created_at
            FROM public.reports AS report JOIN public.identifiers AS identifier
                ON identifier.id = report.identifier_id AND identifier.cycle = report.cycle
            JOIN LATERAL public._eligible_reports(identifier.id, identifier.cycle) AS eligible
                ON eligible.report_id = report.id
            WHERE identifier.id = %(id)s
            ORDER BY report.created_at DESC, report.id DESC
            """,
            {"id": identifier_id},
        )

    async def mark_superseded_for_identifier(self, identifier_id: int) -> int:
        async with self._query(
            """
            UPDATE public.reports AS report SET status = 'superseded', claimed_by = NULL,
                claimed_at = NULL, claim_expires_at = NULL
            FROM public.identifiers AS identifier
            WHERE report.identifier_id = identifier.id AND report.cycle = identifier.cycle
                AND identifier.id = %(id)s AND report.status IN ('open', 'accepted')
            """,
            {"id": identifier_id},
        ) as cursor:
            return cursor.rowcount
