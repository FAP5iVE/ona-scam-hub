from enum import StrEnum


class IdentifierType(StrEnum):
    PHONE = "phone"
    EMAIL = "email"
    SOCIAL = "social"
    WEBSITE = "website"


class IdentifierStatus(StrEnum):
    UNKNOWN = "UNKNOWN"
    PENDING_REVIEW = "PENDING_REVIEW"
    HIGH_RISK = "HIGH_RISK"
    UNDER_APPEAL = "UNDER_APPEAL"
    DELISTED = "DELISTED"


class UserRole(StrEnum):
    REPORTER = "reporter"
    MERCHANT = "merchant"
    MODERATOR = "moderator"
    ADMIN = "admin"
