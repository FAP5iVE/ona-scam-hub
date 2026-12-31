from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import Account, AppSettings, Transaction, require_role
from app.api.response_docs import responses_for
from app.domain.enums import UserRole
from app.schemas.common import Cursor, Id, PageLimit
from app.schemas.merchants import Slug
from app.schemas.moderation import Decision
from app.schemas.reviews import Review, ReviewCreate, ReviewPage, ReviewReply
from app.services import review_service

router = APIRouter()
Reviewer = Annotated[
    Account, Depends(require_role(UserRole.REPORTER, UserRole.MERCHANT, lock=True))
]
Merchant = Annotated[Account, Depends(require_role(UserRole.MERCHANT, lock=True))]
Staff = Annotated[Account, Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN, lock=True))]


@router.post(
    "/merchants/{slug}/reviews",
    status_code=201,
    operation_id="createReview",
    responses=responses_for(201, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["reporter", "merchant"], "x-rate-limit-group": "merchant_write"},
)
async def create_review(
    slug: Slug,
    request_body: ReviewCreate,
    response: Response,
    connection: Transaction,
    account: Reviewer,
) -> Review:
    response.headers["Cache-Control"] = "no-store"
    return await review_service.create_review(connection, slug, account.id, request_body)


@router.get(
    "/merchants/{slug}/reviews",
    operation_id="listReviews",
    responses=responses_for(200, 400, 404, 422, 429),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "reads"},
)
async def list_reviews(
    slug: Slug,
    connection: Transaction,
    settings: AppSettings,
    limit: PageLimit = 20,
    cursor: Cursor | None = None,
) -> ReviewPage:
    return await review_service.list_reviews(connection, settings, slug, limit, cursor)


@router.post(
    "/reviews/{id}/reply",
    status_code=204,
    operation_id="replyReview",
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "merchant_write"},
)
async def reply_review(
    id: Id, request_body: ReviewReply, connection: Transaction, account: Merchant
) -> Response:
    await review_service.reply_review(connection, account.id, int(id), request_body.text)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post(
    "/mod/reviews/{id}/decision",
    status_code=204,
    operation_id="decideReview",
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["moderator", "admin"], "x-rate-limit-group": "staff"},
)
async def decide_review(
    id: Id, request_body: Decision, connection: Transaction, account: Staff
) -> Response:
    await review_service.decide_review(
        connection,
        account.id,
        int(id),
        request_body.claim_token,
        request_body.decision,
        request_body.note,
    )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
