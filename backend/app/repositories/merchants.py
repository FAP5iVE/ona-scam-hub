from dataclasses import dataclass, field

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
        self._ownership = BaseRepository(connection, MerchantOwnership)
        self._phone_subject = BaseRepository(connection, MerchantPhoneSubject)

    async def create(
        self, owner_id: int, slug: str, name: str, description: str | None
    ) -> MerchantProfile:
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

    async def read_by_owner(self, owner_id: int) -> MerchantProfile:
        return await self.execute_returning(
            """
            SELECT profile.slug, profile.name, profile.description, profile.badge,
                profile.phone_status
            FROM public.merchants AS merchant
            JOIN public.public_merchant_profiles AS profile ON profile.slug = merchant.slug
            WHERE merchant.owner_id = %(owner_id)s
            """,
            {"owner_id": owner_id},
        )

    async def read_by_slug(self, slug: str) -> MerchantProfile:
        return await self.execute_returning(
            """
            SELECT slug, name, description, badge, phone_status
            FROM public.public_merchant_profiles WHERE slug = %(slug)s
            """,
            {"slug": slug},
        )

    async def update(
        self, owner_id: int, *, slug: str | None, name: str | None, description: str | None
    ) -> MerchantProfile:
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

    async def verify_phone(self, owner_id: int, identifier_id: int) -> MerchantProfile:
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
