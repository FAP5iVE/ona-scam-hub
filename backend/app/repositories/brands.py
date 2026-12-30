from dataclasses import dataclass

from psycopg import AsyncConnection

from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class BrandRow:
    id: int
    name: str


class BrandsRepository(BaseRepository[BrandRow]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, BrandRow)

    async def list_active(self) -> list[BrandRow]:
        return await self.fetch_all(
            """
            SELECT id, name FROM public.brands WHERE active
            ORDER BY name, id
            """
        )
