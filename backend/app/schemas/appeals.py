from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import Id, Page, StrictObject, Timestamp
from app.schemas.identifiers import IdentifierInput, MaskedIdentifier
from app.schemas.moderation import DecisionNote


class AppealStart(StrictObject):
    identifier: IdentifierInput


class AppealCreate(AppealStart):
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")] = Field(repr=False)
    reason: DecisionNote = Field(repr=False)


class Appeal(StrictObject):
    id: Id
    status: Literal["open", "accepted", "rejected", "withdrawn"]
    masked_identifier: MaskedIdentifier
    created_at: Timestamp


class AppealPage(Page[Appeal]):
    pass
