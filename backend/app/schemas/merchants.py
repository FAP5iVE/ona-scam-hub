from typing import Annotated, Literal, Self

from pydantic import MISSING, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.common import StrictObject
from app.schemas.identifiers import PublicStatus

Slug = Annotated[
    str,
    StringConstraints(min_length=3, max_length=48, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"),
]
MerchantName = Annotated[str, StringConstraints(min_length=1, max_length=120, pattern=r"\S")]
MerchantDescription = Annotated[str, StringConstraints(max_length=500)]
Badge = Literal["none", "phone_verified", "business_verified", "trusted"]


class MerchantCreate(StrictObject):
    slug: Slug
    name: MerchantName
    description: MerchantDescription | MISSING = Field(default=MISSING, repr=False)


class MerchantUpdate(StrictObject):
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    slug: Slug | MISSING = MISSING
    name: MerchantName | MISSING = MISSING
    description: MerchantDescription | MISSING = Field(default=MISSING, repr=False)

    @model_validator(mode="after")
    def _at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one merchant field is required")
        return self


class MerchantProfile(StrictObject):
    slug: Slug
    name: MerchantName
    description: MerchantDescription | MISSING = Field(default=MISSING, repr=False)
    badge: Badge
    phone_status: PublicStatus | MISSING = MISSING


class RatingSummary(StrictObject):
    review_count: Annotated[int, Field(ge=0)]
    average_rating: Annotated[float, Field(ge=1, le=5)] | None


class Merchant(MerchantProfile):
    rating_summary: RatingSummary


class MerchantSelf(MerchantProfile):
    verification_status: Literal["unverified", "pending", "accepted", "rejected"]


class VerificationPending(StrictObject):
    status: Literal["pending"] = "pending"
