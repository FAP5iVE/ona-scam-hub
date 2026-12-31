from datetime import UTC, datetime

from psycopg import AsyncConnection

from app.config import Settings
from app.cursor import CursorCodec
from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.keys import lookup_key
from app.domain.models import Identifier
from app.domain.normalization import NormalizedIdentifier
from app.domain.status_machine import StatusEvent
from app.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.repositories.appeals import AppealRow, AppealsRepository
from app.repositories.identifier_claims import IdentifierClaimsRepository
from app.repositories.identifiers import IdentifiersRepository
from app.repositories.moderation import ModerationRepository
from app.repositories.otp import OtpRepository
from app.repositories.reports import ReportsRepository
from app.schemas.appeals import Appeal, AppealCreate, AppealPage
from app.schemas.moderation import Decision
from app.services.otp_service import OtpDelivery, OtpFailure, issue_scoped_otp, verify_scoped_otp
from app.services.status_service import recompute_status


async def _listed_phone(
    connection: AsyncConnection, subject: NormalizedIdentifier, settings: Settings
) -> Identifier:
    if subject.type is not IdentifierType.PHONE:
        raise NotFoundError(code="not_listed")
    identifiers = IdentifiersRepository(connection)
    key = lookup_key(
        subject.type, subject.normalized_value, settings.IDENTIFIER_HMAC_KEY.get_secret_value()
    )
    public = await identifiers.get_by_lookup_key(key)
    if public is None:
        raise NotFoundError(code="not_listed")
    identifier = await identifiers.lock_by_id(public.identifier_id)
    if identifier.status == IdentifierStatus.UNDER_APPEAL:
        raise ConflictError(code="appeal_open")
    if identifier.status != IdentifierStatus.HIGH_RISK:
        raise NotFoundError(code="not_listed")
    if await AppealsRepository(connection).has_recent_rejection(identifier.id):
        raise ConflictError(code="appeal_cooldown")
    return identifier


def _public_appeal(row: AppealRow, mask: str) -> Appeal:
    return Appeal.model_validate(
        {
            "id": str(row.id),
            "status": row.status,
            "masked_identifier": mask,
            "created_at": row.created_at,
        }
    )


async def start_appeal(
    connection: AsyncConnection,
    claimant_id: int,
    subject: NormalizedIdentifier,
    settings: Settings,
    *,
    delivery_enabled: bool,
) -> OtpDelivery | None:
    identifier = await _listed_phone(connection, subject, settings)
    if not delivery_enabled:
        # A previously issued code must not remain usable after delivery is disabled.
        proof = await OtpRepository(connection).latest(claimant_id, identifier.lookup_key, "appeal")
        if proof is not None and proof.closed_reason is None:
            await OtpRepository(connection).update_attempts(
                proof.id, proof.attempts, datetime.now(UTC), "invalidated"
            )
        return None
    return await issue_scoped_otp(
        connection, claimant_id, identifier.normalized_value, settings, "appeal"
    )


async def create_appeal(
    connection: AsyncConnection, claimant_id: int, request: AppealCreate, settings: Settings
) -> Appeal | OtpFailure:
    # The route holds the user lock. The identifier lock serializes lifecycle changes.
    identifier = await _listed_phone(connection, request.identifier.normalized, settings)
    failure = await verify_scoped_otp(
        connection, claimant_id, identifier.normalized_value, request.code, settings, "appeal"
    )
    if failure is not None:
        return failure
    try:
        claim_id = await IdentifierClaimsRepository(connection).verify(identifier.id, claimant_id)
    except ConflictError:
        raise AuthorizationError() from None
    row = await AppealsRepository(connection).create(
        identifier.id, claim_id, claimant_id, identifier.status, request.reason
    )
    await recompute_status(connection, identifier.id, StatusEvent.APPEAL_OPENED)
    mask = await IdentifiersRepository(connection).masks([identifier.id])
    return _public_appeal(row, mask[identifier.id])


async def list_appeals(
    connection: AsyncConnection,
    settings: Settings,
    claimant_id: int,
    limit: int,
    cursor: str | None,
) -> AppealPage:
    codec = CursorCodec(
        settings.JWT_SECRET, operation="myAppeals", filters={"claimant_id": claimant_id}
    )
    before = codec.decode(cursor) if cursor is not None else None
    rows = await AppealsRepository(connection).list_by_claimant(claimant_id, limit + 1, before)
    page = rows[:limit]
    masks = await IdentifiersRepository(connection).masks([row.identifier_id for row in page])
    return AppealPage(
        items=[_public_appeal(row, masks[row.identifier_id]) for row in page],
        next_cursor=codec.encode(page[-1].created_at, page[-1].id) if len(rows) > limit else None,
    )


async def withdraw_appeal(connection: AsyncConnection, appeal_id: int, claimant_id: int) -> None:
    appeals = AppealsRepository(connection)
    existing = await appeals.get(appeal_id)
    if existing is None:
        raise NotFoundError()
    if existing.claimant_id != claimant_id:
        raise AuthorizationError()
    await IdentifiersRepository(connection).lock_by_id(existing.identifier_id)
    await appeals.withdraw(appeal_id, claimant_id)
    await recompute_status(connection, existing.identifier_id, StatusEvent.APPEAL_WITHDRAWN)


async def decide_appeal(
    connection: AsyncConnection, appeal_id: int, actor_id: int, request: Decision
) -> None:
    existing = await AppealsRepository(connection).get(appeal_id)
    if existing is None:
        raise NotFoundError()
    identifier_id = existing.identifier_id
    await IdentifiersRepository(connection).lock_by_id(identifier_id)
    await ModerationRepository(connection).decide_claim(
        "appeal", appeal_id, actor_id, request.claim_token, request.decision, request.note
    )
    if request.decision == "accept":
        await ReportsRepository(connection).mark_superseded_for_identifier(identifier_id)
        event = StatusEvent.APPEAL_ACCEPTED
    else:
        event = StatusEvent.APPEAL_REJECTED
    await recompute_status(connection, identifier_id, event)
