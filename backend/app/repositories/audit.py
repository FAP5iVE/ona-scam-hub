from dataclasses import dataclass
from datetime import datetime

from psycopg import AsyncConnection

from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class AuditRow:
    id: int
    actor_id: int | None
    action: str
    target_type: str
    target_id: int
    occurred_at: datetime
    request_id: str | None


class AuditRepository:
    def __init__(self, connection: AsyncConnection) -> None:
        self._rows = BaseRepository(connection, AuditRow)

    async def list_page(
        self,
        *,
        limit: int,
        before: tuple[datetime, int] | None = None,
        action: str | None = None,
        target_type: str | None = None,
        actor_id: int | None = None,
    ) -> list[AuditRow]:
        before_time, before_id = before if before is not None else (None, None)
        return await self._rows.fetch_all(
            """
            SELECT id, actor_id, action, target_type, target_id, occurred_at, request_id
            FROM public.audit_log
            WHERE (%(action)s::text IS NULL OR action = %(action)s)
              AND (%(target_type)s::text IS NULL OR target_type = %(target_type)s)
              AND (%(actor_id)s::bigint IS NULL OR actor_id = %(actor_id)s)
              AND (
                  %(before_time)s::timestamptz IS NULL
                  OR (occurred_at, id) < (%(before_time)s, %(before_id)s)
              )
            ORDER BY occurred_at DESC, id DESC
            LIMIT %(limit)s
            """,
            {
                "action": action,
                "target_type": target_type,
                "actor_id": actor_id,
                "before_time": before_time,
                "before_id": before_id,
                "limit": limit,
            },
        )
