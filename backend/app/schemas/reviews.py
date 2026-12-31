from typing import Annotated

from pydantic import MISSING, Field, StringConstraints, field_validator

from app.schemas.common import Id, Page, StrictObject, Timestamp
from app.schemas.references import Tag

Rating = Annotated[int, Field(ge=1, le=5)]
ReviewComment = Annotated[str, StringConstraints(max_length=280)]
ReplyText = Annotated[str, StringConstraints(min_length=1, max_length=280, pattern=r"\S")]


class ReviewCreate(StrictObject):
    rating: Rating
    tag_ids: Annotated[list[Id], Field(min_length=1, json_schema_extra={"uniqueItems": True})]
    comment: ReviewComment | MISSING = Field(default=MISSING, repr=False)

    @field_validator("tag_ids")
    @classmethod
    def _distinct_tags(cls, tags: list[str]) -> list[str]:
        if len(set(tags)) != len(tags):
            raise ValueError("Review tag IDs must be distinct")
        return tags


class ReviewReply(StrictObject):
    text: ReplyText = Field(repr=False)


class Review(StrictObject):
    id: Id
    rating: Rating
    tags: Annotated[list[Tag], Field(min_length=1)]
    created_at: Timestamp
    comment: ReviewComment | MISSING = Field(default=MISSING, repr=False)
    reply: ReplyText | MISSING = Field(default=MISSING, repr=False)


class ReviewPage(Page[Review]):
    pass
