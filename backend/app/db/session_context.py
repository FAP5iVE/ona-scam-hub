from psycopg import AsyncConnection
from psycopg.pq import TransactionStatus


async def set_session_context(
    connection: AsyncConnection, *, actor_id: int | None, request_id: str
) -> None:
    if connection.info.transaction_status != TransactionStatus.INTRANS:
        raise RuntimeError("Audit context requires an active transaction")
    await connection.execute(
        """
        SELECT set_config('app.actor_id', %(actor_id)s, true),
               set_config('app.request_id', %(request_id)s, true)
        """,
        {"actor_id": "" if actor_id is None else str(actor_id), "request_id": request_id},
    )
