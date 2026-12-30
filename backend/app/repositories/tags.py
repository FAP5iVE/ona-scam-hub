from dataclasses import dataclass
from typing import Literal

from psycopg import AsyncConnection

from app.repositories.base import BaseRepository

TagKind = Literal["scam", "review"]


@dataclass(frozen=True, slots=True)
class TagRow:
    id: int
    kind: TagKind
    code: str
    label: str


class TagsRepository(BaseRepository[TagRow]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, TagRow)

    async def list_active(self, kind: TagKind | None = None) -> list[TagRow]:
        return await self.fetch_all(
            """
            SELECT id, kind, code, label FROM public.tags
            WHERE active AND (%(kind)s::text IS NULL OR kind = %(kind)s)
            ORDER BY label, id
            """,
            {"kind": kind},
        )
