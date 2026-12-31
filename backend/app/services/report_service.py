from datetime import UTC, datetime, timedelta
from math import ceil

from psycopg import AsyncConnection
from pydantic import MISSING

from app.config import Settings
from app.cursor import CursorCodec
from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.keys import lookup_key
from app.domain.models import Report as ReportRow
from app.domain.status_machine import StatusEvent
from app.exceptions import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    RateLimitError,
    UnavailableError,
    ValidationDomainError,
)
from app.repositories.identifiers import IdentifiersRepository
from app.repositories.reports import ReportsRepository
from app.repositories.users import Account
from app.schemas.reports import Report, ReportCreate, ReportPage
from app.services.status_service import recompute_status


async def _references(
    connection: AsyncConnection, tag_ids: list[int], brand_id: int | None
) -> None:
    tags = await connection.execute(
        """
        SELECT id FROM public.tags WHERE id = ANY(%(ids)s) AND kind = 'scam' AND active
        ORDER BY id FOR SHARE
        """,
        {"ids": tag_ids},
    )
    if len(await tags.fetchall()) != len(tag_ids):
        raise ValidationDomainError(details={"field": "tag_ids"})
    if brand_id is not None:
        brand = await connection.execute(
            "SELECT id FROM public.brands WHERE id = %(id)s AND active FOR SHARE",
            {"id": brand_id},
        )
        if await brand.fetchone() is None:
            raise ValidationDomainError(details={"field": "brand_id"})


async def _check_daily_limit(connection: AsyncConnection, reporter_id: int) -> None:
    setting = await connection.execute(
        """
        SELECT value, transaction_timestamp() FROM public.app_settings
        WHERE key = 'max_reports_per_reporter_per_day'
        """
    )
    policy = await setting.fetchone()
    if policy is None:
        raise UnavailableError()
    max_reports, transaction_time = policy
    now = transaction_time.astimezone(UTC)
    start = datetime.combine(now.date(), datetime.min.time(), tzinfo=UTC)
    end = start + timedelta(days=1)
    count = await connection.execute(
        """
        SELECT count(*) FROM public.reports
        WHERE reporter_id = %(reporter)s AND created_at >= %(start)s AND created_at < %(end)s
        """,
        {"reporter": reporter_id, "start": start, "end": end},
    )
    row = await count.fetchone()
    assert row is not None
    if row[0] >= max_reports:
        raise RateLimitError(
            code="daily_limit", retry_after_seconds=ceil((end - now).total_seconds())
        )


def _public_report(row: ReportRow, mask: str) -> Report:
    return Report.model_validate(
        {
            "id": str(row.id),
            "status": row.status,
            "masked_identifier": mask,
            "created_at": row.created_at,
        }
    )


async def create_report(
    connection: AsyncConnection, settings: Settings, actor: Account, request: ReportCreate
) -> Report:
    # The route locks the verified reporter before the daily count and identifier lock.
    if not actor.phone_verified:
        raise AuthorizationError(code="unverified_phone")
    subject = request.identifier.normalized
    if subject.type is IdentifierType.PHONE and subject.normalized_value == actor.phone_normalized:
        raise AuthorizationError(code="self_report")
    tag_ids = [int(value) for value in request.tag_ids]
    brand_id = None if request.brand_id is MISSING else int(request.brand_id)
    await _references(connection, tag_ids, brand_id)
    identifiers = IdentifiersRepository(connection)
    key = lookup_key(
        subject.type, subject.normalized_value, settings.IDENTIFIER_HMAC_KEY.get_secret_value()
    )
    existing = await identifiers.get_or_create(subject.type, subject.normalized_value, key)
    identifier = await identifiers.lock_by_id(existing.id)

    ownership = await connection.execute(
        """
        SELECT 1 FROM public.identifier_claims
        WHERE identifier_id = %(identifier)s AND user_id = %(reporter)s AND status = 'verified'
        """,
        {"identifier": identifier.id, "reporter": actor.id},
    )
    if await ownership.fetchone() is not None:
        raise AuthorizationError(code="self_report")
    await _check_daily_limit(connection, actor.id)

    report = await ReportsRepository(connection).create_with_tags(
        reporter_id=actor.id,
        identifier_id=identifier.id,
        cycle=identifier.cycle + (identifier.status == IdentifierStatus.DELISTED),
        channel=request.channel,
        tag_ids=tag_ids,
        brand_id=brand_id,
        description=None if request.description is MISSING else request.description,
    )
    await recompute_status(connection, identifier.id, StatusEvent.REPORT_SUBMITTED)
    masks = await identifiers.masks([identifier.id])
    return _public_report(report, masks[identifier.id])


async def list_reports(
    connection: AsyncConnection,
    settings: Settings,
    reporter_id: int,
    limit: int,
    cursor: str | None,
) -> ReportPage:
    codec = CursorCodec(
        settings.JWT_SECRET, operation="myReports", filters={"reporter_id": reporter_id}
    )
    before = codec.decode(cursor) if cursor is not None else None
    rows = await ReportsRepository(connection).list_by_reporter(reporter_id, limit + 1, before)
    page = rows[:limit]
    masks = await IdentifiersRepository(connection).masks([row.identifier_id for row in page])
    return ReportPage(
        items=[_public_report(row, masks[row.identifier_id]) for row in page],
        next_cursor=codec.encode(page[-1].created_at, page[-1].id) if len(rows) > limit else None,
    )


async def retract_report(connection: AsyncConnection, reporter_id: int, report_id: int) -> None:
    reports = ReportsRepository(connection)
    existing = await reports.get(report_id)
    if existing is None:
        raise NotFoundError()
    if existing.reporter_id != reporter_id:
        raise AuthorizationError()
    await IdentifiersRepository(connection).lock_by_id(existing.identifier_id)
    if await reports.retract(report_id, reporter_id) is None:
        raise ConflictError()
    await recompute_status(connection, existing.identifier_id, StatusEvent.REPORT_RETRACTED)
