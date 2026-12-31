from psycopg import AsyncConnection

from app.domain.moderation import ModerationDecision, QueueKind
from app.domain.status_machine import StatusEvent
from app.exceptions import ConflictError, NotFoundError
from app.repositories.identifiers import IdentifiersRepository
from app.repositories.moderation import ModerationRepository
from app.repositories.reports import ReportsRepository
from app.schemas.moderation import QueueClaim, QueueCount, QueueCounts
from app.services.status_service import recompute_status


async def queue_counts(connection: AsyncConnection, actor_id: int) -> QueueCounts:
    counts = await ModerationRepository(connection).counts(actor_id)
    return QueueCounts(
        counts=[QueueCount(kind=kind, available=count) for kind, count in counts.items()]
    )


async def claim_next(
    connection: AsyncConnection, kind: QueueKind, actor_id: int
) -> QueueClaim | None:
    claim = await ModerationRepository(connection).claim_next(kind, actor_id)
    if claim is None:
        return None
    return QueueClaim.model_validate(
        {
            "kind": kind,
            "id": str(claim.id),
            "claim_expires_at": claim.expires_at,
            "summary": claim.summary,
            "claim_token": claim.token,
            "details": claim.details,
        }
    )


async def release_claim(
    connection: AsyncConnection, kind: QueueKind, item_id: int, actor_id: int, claim_token: str
) -> None:
    await ModerationRepository(connection).release(kind, item_id, actor_id, claim_token)


async def decide_report(
    connection: AsyncConnection,
    report_id: int,
    actor_id: int,
    claim_token: str,
    decision: ModerationDecision,
    note: str,
) -> None:
    report = await ReportsRepository(connection).get(report_id)
    if report is None:
        raise NotFoundError()
    # Report creation and retraction take the identifier lock before touching report rows.
    await IdentifiersRepository(connection).lock_by_id(report.identifier_id)
    await ModerationRepository(connection).decide_claim(
        "report", report_id, actor_id, claim_token, decision, note
    )
    await recompute_status(connection, report.identifier_id, StatusEvent.REPORT_DECIDED)


async def lock_identifier(
    connection: AsyncConnection, identifier_id: int, actor_id: int, note: str, *, lock: bool
) -> None:
    identifier = await IdentifiersRepository(connection).lock_by_id(identifier_id)
    if (identifier.locked_by is not None) == lock:
        raise ConflictError()
    await connection.execute(
        """
        UPDATE public.identifiers SET locked_by = %(actor)s,
            locked_at = CASE WHEN %(locking)s THEN clock_timestamp() ELSE NULL END
        WHERE id = %(id)s
        """,
        {"actor": actor_id if lock else None, "locking": lock, "id": identifier_id},
    )
    await connection.execute(
        """
        INSERT INTO public.identifier_lock_notes (identifier_id, actor_id, request_id, action, note)
        VALUES (%(id)s, %(actor)s, current_setting('app.request_id'), %(action)s, %(note)s)
        """,
        {
            "id": identifier_id,
            "actor": actor_id,
            "action": "lock" if lock else "unlock",
            "note": note,
        },
    )
    await recompute_status(
        connection, identifier_id, StatusEvent.STAFF_LOCKED if lock else StatusEvent.STAFF_UNLOCKED
    )
