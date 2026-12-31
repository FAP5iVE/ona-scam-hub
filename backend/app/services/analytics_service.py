from psycopg import AsyncConnection

from app.repositories.analytics import read_summary
from app.schemas.admin import Analytics


async def summarize(connection: AsyncConnection) -> Analytics:
    return Analytics.model_validate(await read_summary(connection))
