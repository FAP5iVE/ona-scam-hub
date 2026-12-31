from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.api.deps import Account, AppSettings, Transaction, require_role
from app.api.error_handlers import domain_error
from app.api.response_docs import responses_for
from app.api.routers.auth import get_otp_sender
from app.domain.enums import UserRole
from app.exceptions import ValidationDomainError
from app.schemas.auth import OtpAccepted, OtpRequest, OtpVerification
from app.schemas.common import Id
from app.schemas.merchants import (
    Merchant,
    MerchantCreate,
    MerchantSelf,
    MerchantUpdate,
    Slug,
    VerificationPending,
)
from app.schemas.moderation import Decision, Note
from app.security.otp_sender import OtpSender
from app.services import merchant_service, merchant_verification_service

router = APIRouter(prefix="/merchants")
verification_router = APIRouter(prefix="/mod/merchant-verifications")
MerchantUser = Annotated[Account, Depends(require_role(UserRole.MERCHANT))]
MerchantWriter = Annotated[Account, Depends(require_role(UserRole.MERCHANT, lock=True))]
VerificationStaff = Annotated[
    Account, Depends(require_role(UserRole.MODERATOR, UserRole.ADMIN, lock=True))
]


@router.post(
    "",
    status_code=201,
    operation_id="createMerchant",
    responses=responses_for(201, 401, 403, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "merchant_write"},
)
async def create_merchant(
    request_body: MerchantCreate,
    response: Response,
    connection: Transaction,
    account: MerchantWriter,
) -> MerchantSelf:
    response.headers["Cache-Control"] = "no-store"
    return await merchant_service.create_merchant(connection, account, request_body)


@router.get(
    "/me",
    operation_id="myMerchant",
    responses=responses_for(200, 401, 403, 404, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "reads"},
)
async def my_merchant(
    response: Response, connection: Transaction, account: MerchantUser
) -> MerchantSelf:
    response.headers["Cache-Control"] = "no-store"
    return await merchant_service.my_merchant(connection, account.id)


@router.patch(
    "/me",
    operation_id="updateMerchant",
    responses=responses_for(200, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "merchant_write"},
)
async def update_merchant(
    request_body: MerchantUpdate,
    response: Response,
    connection: Transaction,
    account: MerchantWriter,
) -> MerchantSelf:
    response.headers["Cache-Control"] = "no-store"
    return await merchant_service.update_merchant(connection, account.id, request_body)


@router.post(
    "/me/phone/otp/request",
    status_code=202,
    operation_id="requestMerchantOtp",
    responses=responses_for(202, 401, 403, 404, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "otp"},
)
async def request_merchant_otp(
    request_body: OtpRequest,
    response: Response,
    background: BackgroundTasks,
    connection: Transaction,
    settings: AppSettings,
    account: MerchantWriter,
    sender: Annotated[OtpSender | None, Depends(get_otp_sender)],
) -> OtpAccepted:
    delivery = await merchant_service.request_merchant_otp(
        connection, account.id, request_body.phone, settings, delivery_enabled=sender is not None
    )
    if sender is not None and delivery is not None:
        background.add_task(sender.send, delivery.phone, delivery.code)
    response.headers["Cache-Control"] = "no-store"
    return OtpAccepted()


@router.post(
    "/me/phone/otp/verify",
    operation_id="verifyMerchantPhone",
    response_model=MerchantSelf,
    responses=responses_for(200, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "otp"},
)
async def verify_merchant_phone(
    request_body: OtpVerification,
    request: Request,
    response: Response,
    connection: Transaction,
    settings: AppSettings,
    account: MerchantWriter,
) -> MerchantSelf | JSONResponse:
    proof = await merchant_service.verify_merchant_phone(
        connection, account.id, request_body.code, settings
    )
    if isinstance(proof, str):
        return await domain_error(request, ValidationDomainError(code=proof))
    response.headers["Cache-Control"] = "no-store"
    return proof


@router.get(
    "/{slug}",
    operation_id="readMerchant",
    responses=responses_for(200, 404, 422, 429),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "reads"},
)
async def read_merchant(slug: Slug, connection: Transaction) -> Merchant:
    return await merchant_service.read_merchant(connection, slug)


@router.post(
    "/me/verification",
    status_code=202,
    operation_id="submitMerchantVerification",
    responses=responses_for(202, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["merchant"], "x-rate-limit-group": "merchant_write"},
)
async def submit_merchant_verification(
    request_body: Note, response: Response, connection: Transaction, account: MerchantWriter
) -> VerificationPending:
    response.headers["Cache-Control"] = "no-store"
    return await merchant_verification_service.submit_verification(
        connection, account.id, request_body.note
    )


@verification_router.post(
    "/{id}/decision",
    status_code=204,
    operation_id="decideMerchantVerification",
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["moderator", "admin"], "x-rate-limit-group": "staff"},
)
async def decide_merchant_verification(
    id: Id, request_body: Decision, connection: Transaction, account: VerificationStaff
) -> Response:
    await merchant_verification_service.decide_verification(
        connection,
        int(id),
        account.id,
        request_body.claim_token,
        request_body.decision,
        request_body.note,
    )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
