from psycopg import AsyncConnection

from app.config import Settings
from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.keys import lookup_key
from app.domain.normalization import NormalizedIdentifier
from app.domain.status_copy import status_message
from app.exceptions import UnavailableError
from app.repositories.identifiers import IdentifiersRepository
from app.schemas.identifiers import (
    Lookup,
    LookupHighRisk,
    LookupLinks,
    LookupPendingReview,
    LookupUnderAppeal,
    LookupUnknown,
)
from app.schemas.references import Tag
from app.services.status_service import recompute_status


async def lookup_identifier(
    connection: AsyncConnection, identifier: NormalizedIdentifier, settings: Settings
) -> Lookup:
    key = lookup_key(
        identifier.type,
        identifier.normalized_value,
        settings.IDENTIFIER_HMAC_KEY.get_secret_value(),
    )
    identifiers = IdentifiersRepository(connection)
    expired_hold = await identifiers.find_expired_hold(key)
    if expired_hold is not None:
        await recompute_status(connection, expired_hold)
    public = await identifiers.get_by_lookup_key(key)
    status = IdentifierStatus(public.status) if public is not None else IdentifierStatus.UNKNOWN
    message = status_message(status)
    help_link = LookupLinks(how_it_works="/how-it-works")
    if status is IdentifierStatus.HIGH_RISK:
        if (
            public is None
            or public.report_count is None
            or public.tags is None
            or public.last_flagged_at is None
        ):
            raise UnavailableError()
        appeal_available = identifier.type is IdentifierType.PHONE
        return LookupHighRisk(
            status=status,
            message=message,
            appeal_available=appeal_available,
            links=(
                LookupLinks(how_it_works="/how-it-works", appeal="/appeal")
                if appeal_available
                else help_link
            ),
            report_count=public.report_count,
            tags=[Tag.model_validate(tag) for tag in public.tags],
            last_flagged_at=public.last_flagged_at,
        )
    if status is IdentifierStatus.PENDING_REVIEW:
        return LookupPendingReview(
            status=status, message=message, appeal_available=False, links=help_link
        )
    if status is IdentifierStatus.UNDER_APPEAL:
        return LookupUnderAppeal(
            status=status, message=message, appeal_available=False, links=help_link
        )
    return LookupUnknown(
        status=IdentifierStatus.UNKNOWN, message=message, appeal_available=False, links=help_link
    )
