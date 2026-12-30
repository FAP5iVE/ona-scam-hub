from psycopg import AsyncConnection

from app.repositories.brands import BrandsRepository
from app.repositories.tags import TagsRepository
from app.schemas.references import Brand, BrandList, Tag, TagKind, TagList


async def list_tags(connection: AsyncConnection, kind: TagKind | None) -> TagList:
    rows = await TagsRepository(connection).list_active(kind)
    return TagList(
        items=[Tag(id=str(row.id), kind=row.kind, code=row.code, label=row.label) for row in rows]
    )


async def list_brands(connection: AsyncConnection) -> BrandList:
    rows = await BrandsRepository(connection).list_active()
    return BrandList(items=[Brand(id=str(row.id), name=row.name) for row in rows])
