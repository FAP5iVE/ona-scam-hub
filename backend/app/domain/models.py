from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True, slots=True)
class PublicIdentifier:
    identifier_id: int
    status: str
    report_count: int | None
    tags: list[dict[str, str]] | None
    last_flagged_at: datetime | None


@dataclass(frozen=True, slots=True)
class Flag:
    identifier_id: int
    type: str
    masked_identifier: str
    status: str
    report_count: int
    tags: list[dict[str, str]]
    last_flagged_at: datetime


@dataclass(frozen=True, slots=True)
class Identifier:
    id: int
    type: str
    normalized_value: str = field(repr=False)
    lookup_key: bytes = field(repr=False)
    status: str
    cycle: int
    report_count: int
    anomaly_hold: bool
    last_flagged_at: datetime | None
    status_changed_at: datetime
    locked_by: int | None
    locked_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class Report:
    id: int
    reporter_id: int
    identifier_id: int
    cycle: int
    brand_id: int | None
    channel: str
    description: str | None = field(repr=False)
    status: str
    created_at: datetime
