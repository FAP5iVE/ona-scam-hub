from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row


async def read_summary(connection: AsyncConnection) -> dict[str, Any]:
    async with connection.cursor(row_factory=dict_row) as cursor:
        await cursor.execute(
            """
            WITH clock AS (
                SELECT date_trunc('day', statement_timestamp() AT TIME ZONE 'UTC') AS today
            ), days AS (
                SELECT generate_series(today - interval '6 days', today, interval '1 day') AS day
                FROM clock
            ), trend AS (
                SELECT to_char(day, 'YYYY-MM-DD') AS date,
                    (SELECT count(*) FROM public.reports
                     WHERE created_at >= day AT TIME ZONE 'UTC'
                       AND created_at < (day + interval '1 day') AT TIME ZONE 'UTC') AS reports,
                    (SELECT count(*) FROM public.identifiers
                     WHERE status = 'HIGH_RISK'
                       AND last_flagged_at >= day AT TIME ZONE 'UTC'
                       AND last_flagged_at < (day + interval '1 day') AT TIME ZONE 'UTC'
                    ) AS high_risk
                FROM days
            )
            SELECT
                (SELECT count(*) FROM public.reports) AS reports,
                (SELECT count(*) FROM public.identifiers WHERE status = 'HIGH_RISK') AS high_risk,
                (SELECT count(*) FROM public.appeals WHERE status = 'open') AS open_appeals,
                (SELECT count(*) FROM public.merchants) AS merchants,
                (SELECT jsonb_agg(to_jsonb(trend) ORDER BY date) FROM trend) AS trend
            """
        )
        row = await cursor.fetchone()
        assert row is not None
        return row
