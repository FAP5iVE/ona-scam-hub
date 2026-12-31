from psycopg import AsyncConnection

from app.domain.enums import IdentifierStatus
from app.domain.models import Identifier
from app.domain.status_machine import StatusEvent, transition_status
from app.repositories.identifiers import IdentifiersRepository


async def recompute_status(
    connection: AsyncConnection,
    identifier_id: int,
    event: StatusEvent = StatusEvent.RECOMPUTE,
) -> Identifier:
    identifiers = IdentifiersRepository(connection)
    before = await identifiers.lock_by_id(identifier_id)
    current = IdentifierStatus(before.status)
    # Only acceptance establishes DELISTED; the SQL derivation preserves it thereafter.
    if event is StatusEvent.APPEAL_ACCEPTED:
        transition_status(current, event, IdentifierStatus.DELISTED)
        await identifiers.mark_delisted(identifier_id)
    await connection.execute(
        "SELECT public.recompute_identifier_status(%(id)s)", {"id": identifier_id}
    )
    identifier = await identifiers.get_full_by_id(identifier_id)
    assert identifier is not None  # The row remains locked for the caller's transaction.
    transition_status(current, event, IdentifierStatus(identifier.status))
    return identifier
