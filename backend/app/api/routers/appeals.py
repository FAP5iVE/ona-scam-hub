from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.api.deps import Account, AppSettings, Transaction, require_role
from app.api.error_handlers import domain_error
from app.api.response_docs import responses_for
from app.api.routers.auth import get_otp_sender
from app.domain.enums import UserRole
from app.exceptions import ValidationDomainError
from app.schemas.appeals import Appeal, AppealCreate, AppealPage, AppealStart
from app.schemas.auth import OtpAccepted
from app.schemas.common import Cursor, Id, PageLimit
from app.schemas.moderation import Decision
from app.security.otp_sender import OtpSender
from app.services import appeal_service

router = APIRouter()
_claimants = (UserRole.REPORTER, UserRole.MERCHANT)
_staff = (UserRole.MODERATOR, UserRole.ADMIN)
Claimant = Annotated[Account, Depends(require_role(*_claimants))]
LockedClaimant = Annotated[Account, Depends(require_role(*_claimants, lock=True))]
LockedStaff = Annotated[Account, Depends(require_role(*_staff, lock=True))]


@router.post(
    "/appeals/start",
    operation_id="startAppeal",
    status_code=202,
    responses=responses_for(202, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _claimants, "x-rate-limit-group": "otp"},
)
async def start(
    request_body: AppealStart,
    response: Response,
    background: BackgroundTasks,
    connection: Transaction,
    settings: AppSettings,
    account: LockedClaimant,
    sender: Annotated[OtpSender | None, Depends(get_otp_sender)],
) -> OtpAccepted:
    delivery = await appeal_service.start_appeal(
        connection,
        account.id,
        request_body.identifier.normalized,
        settings,
        delivery_enabled=sender is not None,
    )
    if sender is not None and delivery is not None:
        background.add_task(sender.send, delivery.phone, delivery.code)
    response.headers["Cache-Control"] = "no-store"
    return OtpAccepted()


@router.post(
    "/appeals",
    operation_id="createAppeal",
    status_code=201,
    response_model=Appeal,
    responses=responses_for(201, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _claimants, "x-rate-limit-group": "report_submit"},
)
async def create(
    request_body: AppealCreate,
    request: Request,
    response: Response,
    connection: Transaction,
    settings: AppSettings,
    account: LockedClaimant,
) -> Appeal | JSONResponse:
    appeal = await appeal_service.create_appeal(connection, account.id, request_body, settings)
    if isinstance(appeal, str):
        return await domain_error(request, ValidationDomainError(code=appeal))
    response.headers["Cache-Control"] = "no-store"
    return appeal


@router.get(
    "/appeals/mine",
    operation_id="myAppeals",
    responses=responses_for(200, 400, 401, 403, 422, 429, no_store=True),
    openapi_extra={"x-roles": _claimants, "x-rate-limit-group": "reads"},
)
async def mine(
    response: Response,
    connection: Transaction,
    settings: AppSettings,
    account: Claimant,
    limit: PageLimit = 20,
    cursor: Cursor | None = None,
) -> AppealPage:
    response.headers["Cache-Control"] = "no-store"
    return await appeal_service.list_appeals(connection, settings, account.id, limit, cursor)


@router.post(
    "/appeals/{id}/withdraw",
    operation_id="withdrawAppeal",
    status_code=204,
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _claimants, "x-rate-limit-group": "report_submit"},
)
async def withdraw(id: Id, connection: Transaction, account: LockedClaimant) -> Response:
    await appeal_service.withdraw_appeal(connection, int(id), account.id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post(
    "/mod/appeals/{id}/decision",
    operation_id="decideAppeal",
    status_code=204,
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _staff, "x-rate-limit-group": "staff"},
)
async def decide(
    id: Id, request_body: Decision, connection: Transaction, account: LockedStaff
) -> Response:
    await appeal_service.decide_appeal(connection, int(id), account.id, request_body)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
