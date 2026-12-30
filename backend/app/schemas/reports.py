from typing import Annotated, Literal

from pydantic import MISSING, Field, StringConstraints, field_validator

from app.schemas.common import Id, Page, StrictObject, Timestamp
from app.schemas.identifiers import IdentifierInput, MaskedIdentifier

ReportChannel = Literal["mobile_money", "call", "sms", "social", "website", "other"]
ReportStatus = Literal["open", "accepted", "rejected", "retracted", "superseded"]
Description = Annotated[str, StringConstraints(max_length=1000)]


class ReportCreate(StrictObject):
    identifier: IdentifierInput
    tag_ids: Annotated[list[Id], Field(min_length=1, json_schema_extra={"uniqueItems": True})]
    channel: ReportChannel
    brand_id: Id | MISSING = MISSING
    description: Description | MISSING = Field(default=MISSING, repr=False)

    @field_validator("tag_ids")
    @classmethod
    def _distinct_tags(cls, ids: list[str]) -> list[str]:
        if len(set(ids)) != len(ids):
            raise ValueError("Report tag IDs must be distinct")
        return ids


class Report(StrictObject):
    id: Id
    status: ReportStatus
    masked_identifier: MaskedIdentifier
    created_at: Timestamp


class ReportPage(Page[Report]):
    pass
