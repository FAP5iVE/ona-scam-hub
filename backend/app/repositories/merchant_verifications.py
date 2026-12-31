from dataclasses import dataclass

from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation

from app.exceptions import ConflictError
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class VerificationMerchant:
    id: int
    phone_verified: bool


class MerchantVerificationsRepository(BaseRepository[VerificationMerchant]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, VerificationMerchant)

    async def submit(self, merchant_id: int, note: str) -> None:
        try:
            await self._connection.execute(
                """
                INSERT INTO public.merchant_verifications (merchant_id, note)
                VALUES (%(merchant_id)s, %(note)s)
                """,
                {"merchant_id": merchant_id, "note": note},
            )
        except UniqueViolation:
            raise ConflictError(code="verification_pending") from None

    async def lock_merchant_for_decision(self, verification_id: int) -> VerificationMerchant:
        return await self.execute_returning(
            """
            SELECT merchant.id, merchant.phone_verified_at IS NOT NULL AND EXISTS (
                SELECT 1 FROM public.identifier_claims AS claim
                WHERE claim.identifier_id = merchant.identifier_id
                    AND claim.user_id = merchant.owner_id AND claim.status = 'verified'
            ) AS phone_verified
            FROM public.merchant_verifications AS verification
            JOIN public.merchants AS merchant ON merchant.id = verification.merchant_id
            WHERE verification.id = %(verification_id)s FOR UPDATE OF merchant
            """,
            {"verification_id": verification_id},
        )

    async def approve(self, merchant_id: int) -> None:
        await self._connection.execute(
            """
            UPDATE public.merchants SET verification_status = 'verified',
                badge = CASE WHEN badge = 'trusted' THEN badge ELSE 'business_verified' END
            WHERE id = %(merchant_id)s
            """,
            {"merchant_id": merchant_id},
        )
