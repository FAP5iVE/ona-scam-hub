from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hmac import digest
from math import ceil, floor
from typing import Literal

from app.db.database import Database

SubjectKind = Literal["ip", "phone", "phone_ip", "account"]
_LONGEST_WINDOW = timedelta(hours=1)


@dataclass(frozen=True, slots=True)
class Quota:
    group: str
    kind: SubjectKind
    subject: str = field(repr=False)
    ceiling: int
    interval: int

    @property
    def key(self) -> str:
        return f"{self.group}:{self.kind}"


@dataclass(frozen=True, slots=True)
class Exhausted:
    kind: SubjectKind
    retry_after: int


async def charge_quotas(
    database: Database, quotas: list[Quota], secret: str, *, observed_at: datetime | None = None
) -> Exhausted | None:
    if not quotas:
        return None
    async with database.transaction() as connection:
        if observed_at is None:
            clock = await connection.execute("SELECT clock_timestamp()")
            row = await clock.fetchone()
            assert row is not None
            observed_at = row[0]
        epoch = observed_at.timestamp()
        # Charge the outer IP budget first so blocked peers cannot create unbounded inner keys.
        for quota in quotas:
            start = floor(epoch / quota.interval) * quota.interval
            subject_key = digest(
                secret.encode(),
                f"ona:rate-limit:v1\0{quota.key}\0{quota.subject}".encode(),
                "sha256",
            )
            cursor = await connection.execute(
                """
                INSERT INTO public.rate_limit_counters (group_key, subject_key, window_start, count)
                VALUES (%(group)s, %(subject)s, %(start)s, 1)
                ON CONFLICT (group_key, subject_key, window_start) DO UPDATE
                SET count = CASE WHEN rate_limit_counters.count < %(cap)s
                    THEN rate_limit_counters.count + 1 ELSE %(cap)s END
                RETURNING count
                """,
                {
                    "group": quota.key,
                    "subject": subject_key,
                    "start": datetime.fromtimestamp(start, UTC),
                    "cap": quota.ceiling + 1,
                },
            )
            row = await cursor.fetchone()
            assert row is not None
            if row[0] > quota.ceiling:
                return Exhausted(quota.kind, max(1, ceil(start + quota.interval - epoch)))
    return None


async def prune_counters(database: Database) -> None:
    async with database.transaction() as connection:
        await connection.execute(
            """
            DELETE FROM public.rate_limit_counters
            WHERE window_start <= clock_timestamp() - %(retention)s
            """,
            {"retention": _LONGEST_WINDOW},
        )
