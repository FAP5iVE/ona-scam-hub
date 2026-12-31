from psycopg import AsyncConnection
from pydantic import MISSING

from app.config import Settings
from app.cursor import CursorCodec
from app.domain.moderation import ModerationDecision
from app.exceptions import AuthorizationError, NotFoundError, ValidationDomainError
from app.repositories.merchants import MerchantsRepository
from app.repositories.moderation import ModerationRepository
from app.repositories.reviews import PublishedReview, ReviewsRepository
from app.repositories.tags import TagsRepository
from app.schemas.references import Tag
from app.schemas.reviews import Review, ReviewCreate, ReviewPage


def _public_review(review: PublishedReview) -> Review:
    return Review(
        id=str(review.id),
        rating=review.rating,
        tags=[Tag.model_validate(tag) for tag in review.tags],
        created_at=review.created_at,
        comment=MISSING if review.comment is None else review.comment,
        reply=MISSING if review.reply is None else review.reply,
    )


async def create_review(
    connection: AsyncConnection, slug: str, reviewer_id: int, request: ReviewCreate
) -> Review:
    reviews = ReviewsRepository(connection)
    merchant = await reviews.lock_merchant(slug)
    if merchant.owner_id == reviewer_id:
        raise AuthorizationError(code="own_shop")
    tags = [int(tag) for tag in request.tag_ids]
    permitted = {tag.id for tag in await TagsRepository(connection).list_active("review")}
    if not set(tags) <= permitted:
        raise ValidationDomainError()
    comment = None if request.comment is MISSING or not request.comment.strip() else request.comment
    review = await reviews.create(merchant.id, reviewer_id, request.rating, tags, comment)
    await MerchantsRepository(connection).recompute_badge(merchant.id)
    return _public_review(review)


async def list_reviews(
    connection: AsyncConnection, settings: Settings, slug: str, limit: int, cursor: str | None
) -> ReviewPage:
    reviews = ReviewsRepository(connection)
    merchant = await reviews.merchant(slug)
    codec = CursorCodec(
        settings.JWT_SECRET, operation="listReviews", filters={"merchant_id": merchant.id}
    )
    before = codec.decode(cursor) if cursor is not None else None
    rows = await reviews.list_published(merchant.id, limit + 1, before)
    page = rows[:limit]
    return ReviewPage(
        items=[_public_review(row) for row in page],
        next_cursor=codec.encode(page[-1].created_at, page[-1].id) if len(rows) > limit else None,
    )


async def reply_review(
    connection: AsyncConnection, owner_id: int, review_id: int, text: str
) -> None:
    reviews = ReviewsRepository(connection)
    target = await reviews.lock_review_merchant(review_id)
    if not target.published:
        raise NotFoundError()
    if target.owner_id != owner_id:
        raise AuthorizationError()
    await reviews.reply(review_id, target.merchant_id, text)


async def decide_review(
    connection: AsyncConnection,
    actor_id: int,
    review_id: int,
    claim_token: str,
    decision: ModerationDecision,
    note: str,
) -> None:
    target = await ReviewsRepository(connection).lock_review_merchant(review_id)
    await ModerationRepository(connection).decide_claim(
        "review_comment", review_id, actor_id, claim_token, decision, note
    )
    await MerchantsRepository(connection).recompute_badge(target.merchant_id)
