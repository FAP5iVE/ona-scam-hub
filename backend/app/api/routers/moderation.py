from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import Account, Transaction, require_role
from app.api.response_docs import responses_for
from app.domain.enums import UserRole
from app.exceptions import NotFoundError
from app.schemas.common import Id
from app.schemas.moderation import (
    Decision,
    Note,
    QueueClaim,
    QueueClaimRequest,
    QueueCounts,
    QueueReleaseRequest,
)
from app.services import moderation_service

router = APIRouter(prefix="/mod")
_roles = (UserRole.MODERATOR, UserRole.ADMIN)
Staff = Annotated[Account, Depends(require_role(*_roles))]
LockedStaff = Annotated[Account, Depends(require_role(*_roles, lock=True))]
_ROUTE_METADATA = {"x-roles": _roles, "x-rate-limit-group": "staff"}


def _empty() -> Response:
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get(
    "/queue/counts",
    operation_id="queueCounts",
    responses=responses_for(200, 401, 403, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def counts(response: Response, connection: Transaction, account: Staff) -> QueueCounts:
    response.headers["Cache-Control"] = "no-store"
    return await moderation_service.queue_counts(connection, account.id)


@router.post(
    "/queue/claim",
    operation_id="claimQueue",
    response_model=QueueClaim,
    responses=responses_for(200, 401, 403, 409, 422, 429, no_store=True)
    | {204: responses_for(204, no_store=True)[204]},
    openapi_extra=_ROUTE_METADATA,
)
async def claim(
    request_body: QueueClaimRequest,
    response: Response,
    connection: Transaction,
    account: LockedStaff,
) -> QueueClaim | Response:
    claimed = await moderation_service.claim_next(connection, request_body.kind, account.id)
    if claimed is None:
        return _empty()
    response.headers["Cache-Control"] = "no-store"
    return claimed


@router.post(
    "/queue/release",
    operation_id="releaseQueue",
    status_code=204,
    responses=responses_for(204, 401, 403, 409, 422, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def release(
    request_body: QueueReleaseRequest, connection: Transaction, account: LockedStaff
) -> Response:
    await moderation_service.release_claim(
        connection, request_body.kind, int(request_body.id), account.id, request_body.claim_token
    )
    return _empty()


@router.post(
    "/reports/{id}/decision",
    operation_id="decideReport",
    status_code=204,
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def decide_report(
    id: Id, request_body: Decision, connection: Transaction, account: LockedStaff
) -> Response:
    await moderation_service.decide_report(
        connection,
        int(id),
        account.id,
        request_body.claim_token,
        request_body.decision,
        request_body.note,
    )
    return _empty()


@router.post(
    "/identifiers/{id}/lock",
    operation_id="lockIdentifier",
    status_code=204,
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def lock(
    id: Id, request_body: Note, connection: Transaction, account: LockedStaff
) -> Response:
    await moderation_service.lock_identifier(
        connection, int(id), account.id, request_body.note, lock=True
    )
    return _empty()


@router.post(
    "/identifiers/{id}/unlock",
    operation_id="unlockIdentifier",
    status_code=204,
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def unlock(
    id: Id, request_body: Note, connection: Transaction, account: LockedStaff
) -> Response:
    await moderation_service.lock_identifier(
        connection, int(id), account.id, request_body.note, lock=False
    )
    return _empty()


@router.get(
    "/evidence/{id}",
    operation_id="readEvidence",
    status_code=404,
    responses=responses_for(404, 401, 403, 404, 422, 429, no_store=True),
    openapi_extra=_ROUTE_METADATA,
)
async def read_evidence(id: Id, account: Staff) -> Response:
    raise NotFoundError()
