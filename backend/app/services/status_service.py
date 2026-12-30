from psycopg import AsyncConnection
from psycopg.errors import NoDataFound

from app.domain.models import Identifier
from app.exceptions import NotFoundError
from app.repositories.identifiers import IdentifiersRepository


async def recompute_status(connection: AsyncConnection, identifier_id: int) -> Identifier:
    try:
        await connection.execute(
            "SELECT public.recompute_identifier_status(%(id)s)", {"id": identifier_id}
        )
    except NoDataFound:
        raise NotFoundError() from None
    identifier = await IdentifiersRepository(connection).get_full_by_id(identifier_id)
    assert identifier is not None  # The function locked the row for the caller's transaction.
    return identifier
