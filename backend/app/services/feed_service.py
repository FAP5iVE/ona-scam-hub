from psycopg import AsyncConnection

from app.config import Settings
from app.cursor import CursorCodec
from app.domain.enums import IdentifierStatus, IdentifierType
from app.repositories.identifiers import IdentifiersRepository
from app.schemas.identifiers import Flag, FlagPage
from app.schemas.references import Tag


async def list_recent_flags(
    connection: AsyncConnection, settings: Settings, limit: int, cursor: str | None
) -> FlagPage:
    codec = CursorCodec(settings.JWT_SECRET, operation="recentFlags", filters={})
    before = codec.decode(cursor) if cursor is not None else None
    rows = await IdentifiersRepository(connection).list_feed_masked(limit + 1, before)
    page = rows[:limit]
    return FlagPage(
        items=[
            Flag(
                masked_identifier=row.masked_identifier,
                type=IdentifierType(row.type),
                status=IdentifierStatus.HIGH_RISK,
                report_count=row.report_count,
                tags=[Tag.model_validate(tag) for tag in row.tags],
                last_flagged_at=row.last_flagged_at,
            )
            for row in page
        ],
        next_cursor=(
            codec.encode(page[-1].last_flagged_at, page[-1].identifier_id)
            if len(rows) > limit
            else None
        ),
    )
