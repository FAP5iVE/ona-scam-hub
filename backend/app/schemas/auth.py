from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.domain.enums import UserRole


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    phone: Annotated[str, Field(min_length=1, repr=False)]
    password: Annotated[SecretStr, Field(min_length=1)]


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    refresh_token: Annotated[SecretStr, Field(min_length=1)]


class UserSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Annotated[str, Field(pattern=r"^[1-9][0-9]*$")]
    role: UserRole
    phone_verified: bool


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user: UserSummary
    access_token: str = Field(repr=False)
    refresh_token: str = Field(repr=False)
    token_type: Literal["bearer"] = "bearer"


class OtpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    phone: Annotated[str, Field(min_length=1, repr=False)]


class OtpVerification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)
    code: Annotated[str, Field(pattern=r"^[0-9]{6}$", repr=False)]


class OtpAccepted(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted"] = "accepted"
