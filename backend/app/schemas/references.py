from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Id = Annotated[str, Field(pattern=r"^[1-9][0-9]*$")]
TagKind = Literal["scam", "review"]


class Tag(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Id
    kind: TagKind
    code: Annotated[str, Field(min_length=1)]
    label: Annotated[str, Field(min_length=1)]


class TagList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Tag]


class Brand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Id
    name: Annotated[str, Field(min_length=1)]


class BrandList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Brand]
