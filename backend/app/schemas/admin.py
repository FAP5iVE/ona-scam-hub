from typing import Annotated

from pydantic import Field, NonNegativeInt, StringConstraints

from app.domain.enums import UserRole
from app.schemas.common import Id, NonEmptyText, Page, StrictObject, Timestamp


class AuditEvent(StrictObject):
    id: Id
    actor_id: Id | None
    action: NonEmptyText
    target_type: NonEmptyText
    target_id: Id
    occurred_at: Timestamp
    request_id: NonEmptyText | None


class AuditPage(Page[AuditEvent]):
    pass


class ChangeRole(StrictObject):
    role: UserRole = Field(strict=False)


class AnalyticsDay(StrictObject):
    date: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    reports: NonNegativeInt
    high_risk: NonNegativeInt


class Analytics(StrictObject):
    reports: NonNegativeInt
    high_risk: NonNegativeInt
    open_appeals: NonNegativeInt
    merchants: NonNegativeInt
    trend: Annotated[list[AnalyticsDay], Field(min_length=7, max_length=7)]
