from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.deps import Transaction, get_settings
from app.api.error_handlers import domain_error
from app.config import Settings
from app.exceptions import AuthenticationError
from app.schemas.auth import Credentials, RefreshRequest, Session, UserSummary
from app.services.auth_service import authenticated_account, login_account, register_account
from app.services.token_service import close_session, rotate_session

router = APIRouter(prefix="/auth")
bearer = HTTPBearer(scheme_name="bearerAuth", bearerFormat="JWT", auto_error=False)
AppSettings = Annotated[Settings, Depends(get_settings)]


def _session(user_id: int, role: str, verified: bool, access: str, refresh: str) -> Session:
    return Session(
        user=UserSummary.model_validate(
            {"id": str(user_id), "role": role, "phone_verified": verified}
        ),
        access_token=access,
        refresh_token=refresh,
    )


@router.post(
    "/register",
    status_code=201,
    operation_id="register",
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "register"},
)
async def register(
    request_body: Credentials, response: Response, connection: Transaction, settings: AppSettings
) -> Session:
    account, keys = await register_account(
        connection, request_body.phone, request_body.password.get_secret_value(), settings
    )
    response.headers["Cache-Control"] = "no-store"
    return _session(
        account.id, account.role, account.phone_verified, keys.access_token, keys.refresh_token
    )


@router.post(
    "/login",
    operation_id="login",
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "login"},
)
async def login(
    request_body: Credentials, response: Response, connection: Transaction, settings: AppSettings
) -> Session:
    account, keys = await login_account(
        connection, request_body.phone, request_body.password.get_secret_value(), settings
    )
    response.headers["Cache-Control"] = "no-store"
    return _session(
        account.id, account.role, account.phone_verified, keys.access_token, keys.refresh_token
    )


@router.post(
    "/refresh",
    operation_id="refresh",
    response_model=Session,
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "auth"},
)
async def refresh(
    request_body: RefreshRequest,
    request: Request,
    response: Response,
    connection: Transaction,
    settings: AppSettings,
) -> Session | JSONResponse:
    rotation = await rotate_session(
        connection, request_body.refresh_token.get_secret_value(), settings
    )
    if rotation is None:
        return await domain_error(request, AuthenticationError(code="token_invalid"))
    account, keys = rotation
    response.headers["Cache-Control"] = "no-store"
    return _session(
        account.id, account.role, account.phone_verified, keys.access_token, keys.refresh_token
    )


@router.post(
    "/logout",
    status_code=204,
    operation_id="logout",
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "auth"},
)
async def logout(
    request_body: RefreshRequest, connection: Transaction, settings: AppSettings
) -> Response:
    await close_session(connection, request_body.refresh_token.get_secret_value(), settings)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get(
    "/me",
    operation_id="me",
    openapi_extra={
        "x-roles": ["reporter", "merchant", "moderator", "admin"],
        "x-rate-limit-group": "reads",
    },
)
async def me(
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    connection: Transaction,
    settings: AppSettings,
) -> UserSummary:
    if credentials is None:
        raise AuthenticationError()
    account = await authenticated_account(connection, credentials.credentials, settings)
    response.headers["Cache-Control"] = "no-store"
    return UserSummary.model_validate(
        {"id": str(account.id), "role": account.role, "phone_verified": account.phone_verified}
    )
