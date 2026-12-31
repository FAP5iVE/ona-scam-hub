from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import Account, AppSettings, Transaction, require_role
from app.api.response_docs import responses_for
from app.domain.enums import UserRole
from app.schemas.admin import Analytics, AuditPage, ChangeRole
from app.schemas.auth import UserSummary
from app.schemas.common import Cursor, Id, PageLimit
from app.services import admin_service, analytics_service

router = APIRouter(prefix="/admin")
Admin = Annotated[Account, Depends(require_role(UserRole.ADMIN))]


@router.get(
    "/analytics/summary",
    operation_id="analyticsSummary",
    responses=responses_for(200, 401, 403, 429, no_store=True),
    openapi_extra={"x-roles": [UserRole.ADMIN], "x-rate-limit-group": "staff"},
)
async def analytics_summary(
    response: Response, account: Admin, connection: Transaction
) -> Analytics:
    response.headers["Cache-Control"] = "no-store"
    return await analytics_service.summarize(connection)


@router.get(
    "/audit",
    operation_id="auditList",
    responses=responses_for(200, 400, 401, 403, 422, 429, no_store=True),
    openapi_extra={"x-roles": [UserRole.ADMIN], "x-rate-limit-group": "staff"},
)
async def audit_list(
    response: Response,
    account: Admin,
    connection: Transaction,
    settings: AppSettings,
    limit: PageLimit = 20,
    cursor: Cursor | None = None,
    action: str | None = None,
    target_type: str | None = None,
    actor_id: Id | None = None,
) -> AuditPage:
    response.headers["Cache-Control"] = "no-store"
    return await admin_service.list_audit(
        connection,
        settings,
        limit=limit,
        cursor=cursor,
        action=action,
        target_type=target_type,
        actor_id=int(actor_id) if actor_id is not None else None,
    )


@router.post(
    "/users/{id}/role",
    operation_id="changeRole",
    responses=responses_for(200, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": [UserRole.ADMIN], "x-rate-limit-group": "staff"},
)
async def change_role(
    id: Id,
    request_body: ChangeRole,
    response: Response,
    connection: Transaction,
    account: Admin,
) -> UserSummary:
    updated = await admin_service.change_role(connection, account.id, int(id), request_body.role)
    response.headers["Cache-Control"] = "no-store"
    return UserSummary.model_validate(
        {"id": str(updated.id), "role": updated.role, "phone_verified": updated.phone_verified}
    )
