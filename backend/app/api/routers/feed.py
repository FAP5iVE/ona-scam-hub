from fastapi import APIRouter

from app.api.deps import AppSettings, Transaction
from app.api.response_docs import responses_for
from app.schemas.common import Cursor, PageLimit
from app.schemas.identifiers import FlagPage
from app.services.feed_service import list_recent_flags

router = APIRouter(prefix="/feed")


@router.get(
    "/recent-flags",
    operation_id="recentFlags",
    responses=responses_for(200, 400, 422, 429),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "reads"},
)
async def recent_flags(
    connection: Transaction,
    settings: AppSettings,
    limit: PageLimit = 20,
    cursor: Cursor | None = None,
) -> FlagPage:
    return await list_recent_flags(connection, settings, limit, cursor)
