from dataclasses import dataclass, field
from decimal import Decimal

from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation

from app.exceptions import ConflictError, NotFoundError
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class MerchantProfile:
    slug: str
    name: str
    description: str | None = field(repr=False)
    badge: str
    phone_status: str | None
    review_count: int
    average_rating: Decimal | None


@dataclass(frozen=True, slots=True)
class OwnerMerchantProfile(MerchantProfile):
    verification_status: str


@dataclass(frozen=True, slots=True)
class MerchantBadgeInputs:
    proof_badge: str
    review_count: int
    average_rating: Decimal | None


def badge_with_ratings(badge: str, count: int, average: Decimal | None) -> str:
    if badge not in {"business_verified", "trusted"}:
        return badge
    if count >= 5 and average is not None and average >= Decimal("4.5"):
        return "trusted"
    return "business_verified"


@dataclass(frozen=True, slots=True)
class MerchantOwnership:
    id: int
    identifier_id: int | None
    phone_verified: bool
    business_verified: bool
    active_phone_claim: bool


@dataclass(frozen=True, slots=True)
class MerchantPhoneSubject:
    id: int
    canonical_phone: str = field(repr=False)


class MerchantsRepository(BaseRepository[MerchantProfile]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, MerchantProfile)
        self._owner = BaseRepository(connection, OwnerMerchantProfile)
        self._ownership = BaseRepository(connection, MerchantOwnership)
        self._phone_subject = BaseRepository(connection, MerchantPhoneSubject)
        self._badge_inputs = BaseRepository(connection, MerchantBadgeInputs)

    async def create(
        self, owner_id: int, slug: str, name: str, description: str | None
    ) -> OwnerMerchantProfile:
        try:
            await self._connection.execute(
                """
                INSERT INTO public.merchants (owner_id, slug, name, description)
                VALUES (%(owner_id)s, %(slug)s, %(name)s, %(description)s)
                """,
                {"owner_id": owner_id, "slug": slug, "name": name, "description": description},
            )
        except UniqueViolation as error:
            code = "slug_taken" if error.diag.constraint_name == "uq_merchants_slug" else "conflict"
            raise ConflictError(code=code) from None
        return await self.read_by_owner(owner_id)

    async def read_by_owner(self, owner_id: int) -> OwnerMerchantProfile:
        return await self._owner.execute_returning(
            """
            SELECT profile.slug, profile.name, profile.description, profile.badge,
                profile.phone_status, ratings.review_count, ratings.average_rating,
                CASE WHEN merchant.verification_status = 'verified' THEN 'accepted'
                    ELSE coalesce(latest.status, 'unverified') END AS verification_status
            FROM public.merchants AS merchant
            JOIN public.public_merchant_profiles AS profile ON profile.slug = merchant.slug
            CROSS JOIN LATERAL (
                SELECT count(*) AS review_count, avg(review.rating) AS average_rating
                FROM public.public_published_reviews AS review
                WHERE review.merchant_id = merchant.id
            ) AS ratings
            LEFT JOIN LATERAL (
                SELECT verification.status
                FROM public.merchant_verifications AS verification
                WHERE verification.merchant_id = merchant.id
                ORDER BY verification.submitted_at DESC, verification.id DESC
                LIMIT 1
            ) AS latest ON true
            WHERE merchant.owner_id = %(owner_id)s
            """,
            {"owner_id": owner_id},
        )

    async def read_by_slug(self, slug: str) -> MerchantProfile:
        return await self.execute_returning(
            """
            SELECT profile.slug, profile.name, profile.description, profile.badge,
                profile.phone_status, ratings.review_count, ratings.average_rating
            FROM public.public_merchant_profiles AS profile
            JOIN public.merchants AS merchant ON merchant.slug = profile.slug
            CROSS JOIN LATERAL (
                SELECT count(*) AS review_count, avg(review.rating) AS average_rating
                FROM public.public_published_reviews AS review
                WHERE review.merchant_id = merchant.id
            ) AS ratings
            WHERE profile.slug = %(slug)s
            """,
            {"slug": slug},
        )

    async def update(
        self, owner_id: int, *, slug: str | None, name: str | None, description: str | None
    ) -> OwnerMerchantProfile:
        try:
            cursor = await self._connection.execute(
                """
                UPDATE public.merchants SET slug = coalesce(%(slug)s, slug),
                    name = coalesce(%(name)s, name),
                    description = coalesce(%(description)s, description)
                WHERE owner_id = %(owner_id)s
                """,
                {"owner_id": owner_id, "slug": slug, "name": name, "description": description},
            )
        except UniqueViolation:
            # The update cannot change owner_id or identifier_id.
            raise ConflictError(code="slug_taken") from None
        if cursor.rowcount == 0:
            raise NotFoundError()
        return await self.read_by_owner(owner_id)

    async def lock_by_owner(self, owner_id: int) -> MerchantOwnership:
        return await self._ownership.execute_returning(
            """
            SELECT id, identifier_id, phone_verified_at IS NOT NULL AS phone_verified,
                verification_status = 'verified' AS business_verified, EXISTS (
                    SELECT 1 FROM public.identifier_claims AS claim
                    WHERE claim.identifier_id = merchant.identifier_id
                      AND claim.user_id = merchant.owner_id AND claim.status = 'verified'
                ) AS active_phone_claim
            FROM public.merchants AS merchant WHERE owner_id = %(owner_id)s FOR UPDATE
            """,
            {"owner_id": owner_id},
        )

    async def phone_subject(self, subject_key: bytes) -> MerchantPhoneSubject | None:
        return await self._phone_subject.fetch_one(
            """
            SELECT id, normalized_value AS canonical_phone FROM public.identifiers
            WHERE type = 'phone' AND lookup_key = %(subject_key)s
            """,
            {"subject_key": subject_key},
        )

    async def verify_phone(self, owner_id: int, identifier_id: int) -> OwnerMerchantProfile:
        try:
            cursor = await self._connection.execute(
                """
                UPDATE public.merchants SET identifier_id = %(identifier_id)s,
                    phone_verified_at = coalesce(phone_verified_at, clock_timestamp()),
                    badge = CASE WHEN badge = 'none' THEN 'phone_verified' ELSE badge END
                WHERE owner_id = %(owner_id)s AND
                    (phone_verified_at IS NULL OR identifier_id = %(identifier_id)s)
                """,
                {"owner_id": owner_id, "identifier_id": identifier_id},
            )
        except UniqueViolation:
            raise ConflictError() from None
        if cursor.rowcount != 1:
            raise ConflictError()
        return await self.read_by_owner(owner_id)

    async def recompute_badge(self, merchant_id: int, *, approve_business: bool = False) -> None:
        # Hold the merchant row lock so concurrent reviews and verification serialize.
        proof = await self._badge_inputs.execute_returning(
            """
            SELECT CASE
                    WHEN %(approve_business)s OR merchant.verification_status = 'verified'
                        THEN 'business_verified'
                    WHEN merchant.phone_verified_at IS NOT NULL THEN 'phone_verified'
                    ELSE 'none' END AS proof_badge,
                ratings.review_count, ratings.average_rating
            FROM public.merchants AS merchant
            CROSS JOIN LATERAL (
                SELECT count(*) AS review_count, avg(review.rating) AS average_rating
                FROM public.public_published_reviews AS review
                WHERE review.merchant_id = merchant.id
            ) AS ratings
            WHERE merchant.id = %(merchant_id)s
            """,
            {"merchant_id": merchant_id, "approve_business": approve_business},
        )
        badge = badge_with_ratings(proof.proof_badge, proof.review_count, proof.average_rating)
        await self._connection.execute(
            """
            UPDATE public.merchants
            SET badge = %(badge)s, verification_status = CASE WHEN %(approve_business)s
                THEN 'verified' ELSE verification_status END
            WHERE id = %(merchant_id)s AND
                (badge <> %(badge)s OR (%(approve_business)s AND verification_status <> 'verified'))
            """,
            {"merchant_id": merchant_id, "approve_business": approve_business, "badge": badge},
        )
