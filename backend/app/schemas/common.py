from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

_MAX_BIGINT = 9_223_372_036_854_775_807


class StrictObject(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


def _check_id(value: str) -> str:
    if int(value) > _MAX_BIGINT:
        raise ValueError("ID exceeds the supported bigint range")
    return value


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


Id = Annotated[
    str, StringConstraints(pattern=r"^[1-9][0-9]*$", max_length=19), AfterValidator(_check_id)
]
Timestamp = Annotated[AwareDatetime, AfterValidator(_utc)]
Cursor = Annotated[str, StringConstraints(min_length=1)]
PageLimit = Annotated[int, Field(ge=1, le=50)]
NonEmptyText = Annotated[str, StringConstraints(min_length=1)]


class Page[T](StrictObject):
    items: list[T]
    next_cursor: Cursor | None
