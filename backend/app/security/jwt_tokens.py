from datetime import datetime, timedelta
from typing import Annotated, Literal
from uuid import uuid4

import jwt
from pydantic import UUID4, BaseModel, ConfigDict, Field, StrictInt, ValidationError

from app.config import Settings
from app.domain.enums import UserRole
from app.exceptions import AuthenticationError

TokenType = Literal["access", "refresh"]
_ALGORITHM = "HS256"
_MAX_BIGINT = 9_223_372_036_854_775_807


class TokenClaims(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sub: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
    role: UserRole
    jti: UUID4
    type: TokenType
    exp: StrictInt
    iat: StrictInt

    @property
    def user_id(self) -> int:
        return int(self.sub)


def issue_token(
    user_id: int,
    role: UserRole,
    token_type: TokenType,
    settings: Settings,
    issued_at: datetime,
) -> str:
    lifetime = (
        timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)
        if token_type == "access"
        else timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS)
    )
    claims = TokenClaims(
        sub=str(user_id),
        role=role,
        jti=uuid4(),
        type=token_type,
        iat=int(issued_at.timestamp()),
        exp=int((issued_at + lifetime).timestamp()),
    )
    return jwt.encode(
        claims.model_dump(mode="json"), settings.JWT_SECRET.get_secret_value(), algorithm=_ALGORITHM
    )


def read_token(
    value: str, expected: TokenType, settings: Settings, *, allow_expired_refresh: bool = False
) -> TokenClaims:
    code = "auth_invalid" if expected == "access" else "token_invalid"
    try:
        payload = jwt.decode(
            value,
            settings.JWT_SECRET.get_secret_value(),
            algorithms=[_ALGORITHM],
            options={
                "require": ["sub", "role", "jti", "type", "exp", "iat"],
                "verify_exp": expected == "access" or not allow_expired_refresh,
            },
        )
        claims = TokenClaims.model_validate(payload)
    except (jwt.InvalidTokenError, ValidationError, ValueError, OverflowError, TypeError):
        raise AuthenticationError(code=code) from None
    if claims.type != expected or claims.user_id > _MAX_BIGINT or claims.exp <= claims.iat:
        raise AuthenticationError(code=code)
    return claims
