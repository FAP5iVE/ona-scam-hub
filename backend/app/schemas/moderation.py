from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.domain.moderation import ModerationDecision, QueueKind
from app.schemas.common import Id, NonEmptyText, StrictObject, Timestamp
from app.schemas.reports import ReportChannel

ClaimToken = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    ),
]

DecisionNote = Annotated[
    str,
    StringConstraints(min_length=1, max_length=1000, pattern=r"\S"),
    AfterValidator(str.strip),
]


class QueueCount(StrictObject):
    kind: QueueKind
    available: Annotated[int, Field(ge=0)]


class QueueCounts(StrictObject):
    counts: list[QueueCount]


class QueueClaimRequest(StrictObject):
    kind: QueueKind


class QueueReleaseRequest(StrictObject):
    kind: QueueKind
    id: Id
    claim_token: ClaimToken = Field(repr=False)


class IdentifierDetails(StrictObject):
    identifier_id: Id
    identifier_type: Literal["phone", "email", "social", "website"]
    identifier_value: NonEmptyText = Field(repr=False)


class ReportDetails(IdentifierDetails):
    kind: Literal["report"]
    channel: ReportChannel
    tag_labels: list[str]
    description: str | None = Field(repr=False)
    brand: str | None
    created_at: Timestamp


class AppealDetails(IdentifierDetails):
    kind: Literal["appeal"]
    prior_status: Literal["UNKNOWN", "PENDING_REVIEW", "HIGH_RISK", "DELISTED"]
    reason: str = Field(repr=False)
    created_at: Timestamp


class VerificationDetails(StrictObject):
    kind: Literal["merchant_verification"]
    merchant_slug: str
    merchant_name: str
    note: str = Field(repr=False)
    submitted_at: Timestamp


class ReviewDetails(StrictObject):
    kind: Literal["review_comment"]
    merchant_slug: str
    merchant_name: str
    rating: Annotated[int, Field(ge=1, le=5)]
    tag_labels: list[str]
    comment: str = Field(repr=False)
    created_at: Timestamp


CaseDetails = Annotated[
    ReportDetails | AppealDetails | VerificationDetails | ReviewDetails,
    Field(discriminator="kind"),
]


class QueueClaim(StrictObject):
    kind: QueueKind
    id: Id
    claim_expires_at: Timestamp
    summary: NonEmptyText
    claim_token: ClaimToken = Field(repr=False)
    details: CaseDetails = Field(repr=False)

    @model_validator(mode="after")
    def _matching_kind(self) -> Self:
        if self.kind != self.details.kind:
            raise ValueError("Claim kind and case details must match")
        return self


class Decision(StrictObject):
    claim_token: ClaimToken = Field(repr=False)
    decision: ModerationDecision
    note: DecisionNote = Field(repr=False)


class Note(StrictObject):
    note: DecisionNote = Field(repr=False)
