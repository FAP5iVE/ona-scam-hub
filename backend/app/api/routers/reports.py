from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import Account, AppSettings, Transaction, require_role
from app.api.response_docs import responses_for
from app.domain.enums import UserRole
from app.schemas.common import Cursor, Id, PageLimit
from app.schemas.reports import Report, ReportCreate, ReportPage
from app.services import report_service

router = APIRouter(prefix="/reports")
_roles = (UserRole.REPORTER, UserRole.MERCHANT)
Reporter = Annotated[Account, Depends(require_role(*_roles))]
LockedReporter = Annotated[Account, Depends(require_role(*_roles, lock=True))]


@router.post(
    "",
    status_code=201,
    operation_id="createReport",
    responses=responses_for(201, 401, 403, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _roles, "x-rate-limit-group": "report_submit"},
)
async def create_report(
    request_body: ReportCreate,
    response: Response,
    connection: Transaction,
    settings: AppSettings,
    account: LockedReporter,
) -> Report:
    response.headers["Cache-Control"] = "no-store"
    return await report_service.create_report(connection, settings, account, request_body)


@router.get(
    "/mine",
    operation_id="myReports",
    responses=responses_for(200, 400, 401, 403, 422, 429, no_store=True),
    openapi_extra={"x-roles": _roles, "x-rate-limit-group": "reads"},
)
async def my_reports(
    response: Response,
    connection: Transaction,
    settings: AppSettings,
    account: Reporter,
    limit: PageLimit = 20,
    cursor: Cursor | None = None,
) -> ReportPage:
    response.headers["Cache-Control"] = "no-store"
    return await report_service.list_reports(connection, settings, account.id, limit, cursor)


@router.post(
    "/{id}/retract",
    status_code=204,
    operation_id="retractReport",
    responses=responses_for(204, 401, 403, 404, 409, 422, 429, no_store=True),
    openapi_extra={"x-roles": _roles, "x-rate-limit-group": "report_submit"},
)
async def retract(id: Id, connection: Transaction, account: Reporter) -> Response:
    await report_service.retract_report(connection, account.id, int(id))
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
