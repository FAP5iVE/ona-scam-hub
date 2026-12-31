from dataclasses import dataclass, field
from datetime import datetime

from psycopg import AsyncConnection
from psycopg.errors import UniqueViolation

from app.exceptions import ConflictError
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class ReviewMerchant:
    id: int
    owner_id: int


@dataclass(frozen=True, slots=True)
class ReviewTarget:
    merchant_id: int
    owner_id: int
    published: bool


@dataclass(frozen=True, slots=True)
class PublishedReview:
    id: int
    rating: int
    tags: list[dict[str, str]]
    created_at: datetime
    comment: str | None = field(repr=False)
    reply: str | None = field(repr=False)


class ReviewsRepository(BaseRepository[PublishedReview]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, PublishedReview)
        self._merchants = BaseRepository(connection, ReviewMerchant)
        self._targets = BaseRepository(connection, ReviewTarget)

    async def merchant(self, slug: str) -> ReviewMerchant:
        return await self._merchants.execute_returning(
            "SELECT id, owner_id FROM public.merchants WHERE slug = %(slug)s",
            {"slug": slug},
        )

    async def lock_merchant(self, slug: str) -> ReviewMerchant:
        return await self._merchants.execute_returning(
            "SELECT id, owner_id FROM public.merchants WHERE slug = %(slug)s FOR UPDATE",
            {"slug": slug},
        )

    async def lock_review_merchant(self, review_id: int) -> ReviewTarget:
        return await self._targets.execute_returning(
            """
            SELECT review.merchant_id, merchant.owner_id, review.published
            FROM public.reviews AS review
            JOIN public.merchants AS merchant ON merchant.id = review.merchant_id
            WHERE review.id = %(review_id)s FOR UPDATE OF merchant
            """,
            {"review_id": review_id},
        )

    async def create(
        self, merchant_id: int, reviewer_id: int, rating: int, tags: list[int], comment: str | None
    ) -> PublishedReview:
        try:
            cursor = await self._connection.execute(
                """
                INSERT INTO public.reviews
                    (merchant_id, reviewer_id, rating, comment, comment_status)
                VALUES (%(merchant_id)s, %(reviewer_id)s, %(rating)s, %(comment)s,
                        CASE WHEN %(comment)s::text IS NULL THEN 'none' ELSE 'pending' END)
                RETURNING id
                """,
                {
                    "merchant_id": merchant_id,
                    "reviewer_id": reviewer_id,
                    "rating": rating,
                    "comment": comment,
                },
            )
            row = await cursor.fetchone()
            assert row is not None
            review_id = row[0]
        except UniqueViolation:
            raise ConflictError(code="duplicate_review") from None
        await self._connection.execute(
            """
            INSERT INTO public.review_tags (review_id, tag_id)
            SELECT %(review_id)s, unnest(%(tags)s::bigint[])
            """,
            {"review_id": review_id, "tags": tags},
        )
        return await self.execute_returning(
            """
            SELECT id, rating, tags, created_at, comment, reply
            FROM public.public_published_reviews WHERE id = %(review_id)s
            """,
            {"review_id": review_id},
        )

    async def list_published(
        self, merchant_id: int, limit: int, before: tuple[datetime, int] | None
    ) -> list[PublishedReview]:
        return await self.fetch_all(
            """
            SELECT id, rating, tags, created_at, comment, reply
            FROM public.public_published_reviews
            WHERE merchant_id = %(merchant_id)s AND (
                %(before_at)s::timestamptz IS NULL
                OR (created_at, id) < (%(before_at)s, %(before_id)s)
            )
            ORDER BY created_at DESC, id DESC LIMIT %(limit)s
            """,
            {
                "merchant_id": merchant_id,
                "before_at": before[0] if before else None,
                "before_id": before[1] if before else None,
                "limit": limit,
            },
        )

    async def reply(self, review_id: int, merchant_id: int, text: str) -> None:
        try:
            await self._connection.execute(
                """
                INSERT INTO public.review_replies (review_id, merchant_id, text)
                VALUES (%(review_id)s, %(merchant_id)s, %(text)s)
                """,
                {"review_id": review_id, "merchant_id": merchant_id, "text": text},
            )
        except UniqueViolation:
            raise ConflictError() from None
