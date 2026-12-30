from typing import Annotated, Literal, Self

from pydantic import MISSING, Field, PrivateAttr, StringConstraints, model_validator

from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.normalization import NormalizedIdentifier, normalize
from app.schemas.common import NonEmptyText, Page, StrictObject, Timestamp
from app.schemas.references import Tag

MaskedIdentifier = Annotated[
    str,
    StringConstraints(
        pattern=(
            r"^(?:\*{3}|\+265 \*{6}[0-9]{2}|\*{3}@[a-z0-9-]+(?:\.[a-z0-9-]+)+"
            r"|(?:facebook|instagram|tiktok|whatsapp|x):\*{3})$"
        )
    ),
]
PublicStatus = Literal[
    IdentifierStatus.UNKNOWN,
    IdentifierStatus.PENDING_REVIEW,
    IdentifierStatus.HIGH_RISK,
    IdentifierStatus.UNDER_APPEAL,
]
Count = Annotated[int, Field(ge=0)]


class IdentifierInput(StrictObject):
    type: Annotated[IdentifierType, Field(strict=False)]
    value: Annotated[str, StringConstraints(min_length=1, max_length=512, pattern=r"\S")] = Field(
        repr=False
    )
    _normalized: NormalizedIdentifier = PrivateAttr()

    @model_validator(mode="after")
    def _normalize_value(self) -> Self:
        self._normalized = normalize(self.type, self.value)
        return self

    @property
    def normalized(self) -> NormalizedIdentifier:
        return self._normalized


class LookupLinks(StrictObject):
    how_it_works: Literal["/how-it-works"]
    appeal: Literal["/appeal"] | MISSING = MISSING


class _LookupState(StrictObject):
    message: NonEmptyText
    appeal_available: bool
    links: LookupLinks


class LookupUnknown(_LookupState):
    status: Literal[IdentifierStatus.UNKNOWN]


class LookupPendingReview(_LookupState):
    status: Literal[IdentifierStatus.PENDING_REVIEW]


class LookupUnderAppeal(_LookupState):
    status: Literal[IdentifierStatus.UNDER_APPEAL]


class LookupHighRisk(_LookupState):
    status: Literal[IdentifierStatus.HIGH_RISK]
    report_count: Count
    tags: list[Tag]
    last_flagged_at: Timestamp


Lookup = Annotated[
    LookupUnknown | LookupPendingReview | LookupHighRisk | LookupUnderAppeal,
    Field(discriminator="status"),
]


class Flag(StrictObject):
    masked_identifier: MaskedIdentifier
    type: Annotated[IdentifierType, Field(strict=False)]
    status: Literal[IdentifierStatus.HIGH_RISK]
    report_count: Count
    tags: list[Tag]
    last_flagged_at: Timestamp


class FlagPage(Page[Flag]):
    pass
