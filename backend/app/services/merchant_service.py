from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from psycopg import AsyncConnection
from pydantic import MISSING

from app.config import Settings
from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.keys import lookup_key
from app.domain.normalization import normalize
from app.exceptions import AuthorizationError, ConflictError
from app.repositories.identifier_claims import IdentifierClaimsRepository
from app.repositories.identifiers import IdentifiersRepository
from app.repositories.merchants import (
    MerchantProfile,
    MerchantsRepository,
    OwnerMerchantProfile,
    badge_with_ratings,
)
from app.repositories.otp import OtpRepository
from app.repositories.users import Account
from app.schemas.merchants import Merchant, MerchantCreate, MerchantSelf, MerchantUpdate
from app.security.otp_sender import synthetic_phone
from app.services.otp_service import (
    OtpDelivery,
    OtpFailure,
    issue_scoped_otp,
    verify_scoped_otp,
)
from app.services.status_service import recompute_status


def _profile_fields(profile: MerchantProfile) -> dict[str, object]:
    return {
        "slug": profile.slug,
        "name": profile.name,
        "badge": badge_with_ratings(profile.badge, profile.review_count, profile.average_rating),
        **({"description": profile.description} if profile.description is not None else {}),
        **(
            {"phone_status": IdentifierStatus(profile.phone_status)}
            if profile.phone_status is not None
            else {}
        ),
    }


def _owner_summary(profile: OwnerMerchantProfile) -> MerchantSelf:
    return MerchantSelf.model_validate(
        {**_profile_fields(profile), "verification_status": profile.verification_status}
    )


async def create_merchant(
    connection: AsyncConnection, account: Account, request: MerchantCreate
) -> MerchantSelf:
    if not account.phone_verified:
        raise AuthorizationError(code="unverified_phone")
    profile = await MerchantsRepository(connection).create(
        account.id,
        request.slug,
        request.name,
        None if request.description is MISSING else request.description,
    )
    return _owner_summary(profile)


async def my_merchant(connection: AsyncConnection, owner_id: int) -> MerchantSelf:
    return _owner_summary(await MerchantsRepository(connection).read_by_owner(owner_id))


async def read_merchant(connection: AsyncConnection, slug: str) -> Merchant:
    profile = await MerchantsRepository(connection).read_by_slug(slug)
    average = profile.average_rating
    return Merchant.model_validate(
        {
            **_profile_fields(profile),
            "rating_summary": {
                "review_count": profile.review_count,
                "average_rating": (
                    average.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if average is not None
                    else None
                ),
            },
        }
    )


async def update_merchant(
    connection: AsyncConnection, owner_id: int, request: MerchantUpdate
) -> MerchantSelf:
    updated = await MerchantsRepository(connection).update(
        owner_id,
        slug=None if request.slug is MISSING else request.slug,
        name=None if request.name is MISSING else request.name,
        description=None if request.description is MISSING else request.description,
    )
    return _owner_summary(updated)


async def request_merchant_otp(
    connection: AsyncConnection,
    owner_id: int,
    phone: str,
    settings: Settings,
    *,
    delivery_enabled: bool,
) -> OtpDelivery | None:
    # User lock comes from the route, then merchant ownership and the scoped proof.
    await MerchantsRepository(connection).lock_by_owner(owner_id)
    canonical = normalize(IdentifierType.PHONE, phone).normalized_value
    key = lookup_key(
        IdentifierType.PHONE, canonical, settings.IDENTIFIER_HMAC_KEY.get_secret_value()
    )
    can_deliver = delivery_enabled and synthetic_phone(canonical)
    proofs = OtpRepository(connection)
    await proofs.invalidate_other_subjects(
        owner_id, "merchant_phone", key if can_deliver else None, datetime.now(UTC)
    )
    if not can_deliver:
        return None
    await IdentifiersRepository(connection).get_or_create(IdentifierType.PHONE, canonical, key)
    return await issue_scoped_otp(connection, owner_id, canonical, settings, "merchant_phone")


async def verify_merchant_phone(
    connection: AsyncConnection, owner_id: int, code: str, settings: Settings
) -> MerchantSelf | OtpFailure:
    merchants = MerchantsRepository(connection)
    ownership = await merchants.lock_by_owner(owner_id)
    key = await OtpRepository(connection).latest_subject(owner_id, "merchant_phone")
    if key is None:
        return "otp_wrong"
    subject = await merchants.phone_subject(key)
    if subject is None:
        return "otp_wrong"
    failure = await verify_scoped_otp(
        connection, owner_id, subject.canonical_phone, code, settings, "merchant_phone"
    )
    if failure is not None:
        return failure
    if ownership.phone_verified and ownership.identifier_id != subject.id:
        raise ConflictError()
    await IdentifiersRepository(connection).lock_by_id(subject.id)
    await IdentifierClaimsRepository(connection).verify(subject.id, owner_id)
    await recompute_status(connection, subject.id)
    return _owner_summary(await merchants.verify_phone(owner_id, subject.id))
