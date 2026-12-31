from pydantic import Field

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
