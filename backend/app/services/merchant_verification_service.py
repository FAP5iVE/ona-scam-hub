from psycopg import AsyncConnection

from app.domain.moderation import ModerationDecision
from app.exceptions import AuthorizationError, ConflictError
from app.repositories.merchant_verifications import MerchantVerificationsRepository
from app.repositories.merchants import MerchantsRepository
from app.repositories.moderation import ModerationRepository
from app.schemas.merchants import VerificationPending


async def submit_verification(
    connection: AsyncConnection, owner_id: int, note: str
) -> VerificationPending:
    merchant = await MerchantsRepository(connection).lock_by_owner(owner_id)
    if not merchant.phone_verified or not merchant.active_phone_claim or merchant.business_verified:
        raise AuthorizationError()
    await MerchantVerificationsRepository(connection).submit(merchant.id, note)
    return VerificationPending()


async def decide_verification(
    connection: AsyncConnection,
    verification_id: int,
    actor_id: int,
    claim_token: str,
    decision: ModerationDecision,
    note: str,
) -> None:
    verifications = MerchantVerificationsRepository(connection)
    # Take the merchant lock before queue mutation, as on submission.
    merchant = await verifications.lock_merchant_for_decision(verification_id)
    if decision == "accept" and not merchant.phone_verified:
        raise ConflictError(code="claim_conflict")
    await ModerationRepository(connection).decide_claim(
        "merchant_verification", verification_id, actor_id, claim_token, decision, note
    )
    if decision == "accept":
        await MerchantsRepository(connection).recompute_badge(merchant.id, approve_business=True)
