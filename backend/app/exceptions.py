import re
from typing import ClassVar

_MESSAGES = {
    "invalid_cursor": "This page reference is invalid. Start from the first page.",
    "auth_invalid": "Log in to use this feature.",
    "invalid_credentials": "Log in failed. Check your details and try again.",
    "token_invalid": "Your session has ended. Log in again.",
    "forbidden": "You do not have access to this action.",
    "own_shop": "You cannot review your own shop.",
    "self_report": "You cannot report an identifier you own.",
    "unverified_phone": "Verify your phone before using this feature.",
    "not_found": "We could not find that record.",
    "not_listed": "This identifier is not available for appeal.",
    "appeal_cooldown": "Wait before starting another appeal.",
    "appeal_open": "An appeal is already open for this identifier.",
    "claim_conflict": "That review claim is no longer available.",
    "conflict": "This record changed. Reload and try again.",
    "duplicate_phone": "An account already uses that phone number.",
    "duplicate_report": "An active report already exists for this identifier.",
    "duplicate_review": "You already reviewed this shop.",
    "slug_taken": "That shop address is already in use.",
    "verification_pending": "A verification request is already pending.",
    "otp_expired": "That code expired. Request a new code.",
    "otp_locked": "No attempts remain. Request a new code.",
    "otp_wrong": "That code did not match.",
    "validation_error": "Check your input and try again.",
    "daily_limit": "You reached the report limit for today.",
    "rate_limited": "Too many requests. Wait and try again.",
    "internal_error": "Something went wrong. Try again.",
    "unavailable": "The service is not ready. Try again shortly.",
}
ERROR_CODES = _MESSAGES.keys() | {"method_not_allowed"}


class DomainError(Exception):
    http_status = 500
    _codes: ClassVar[tuple[str, ...]] = ("internal_error",)

    def __init__(self, *, code: str | None = None, details: dict[str, str] | None = None) -> None:
        self.code = self._codes[0] if code is None else code
        if self.code not in self._codes:
            raise ValueError("Unsupported error code")
        if details and (
            details.keys() - {"field", "reason"}
            or any(not re.fullmatch("[a-z][a-z0-9_]{0,63}", hint) for hint in details.values())
        ):
            raise ValueError("Only field and reason codes are allowed")
        self.details = details.copy() if details else None
        self.message = _MESSAGES[self.code]
        super().__init__(self.message)


class ValidationDomainError(DomainError):
    http_status = 422
    _codes = ("validation_error", "otp_wrong", "otp_expired", "otp_locked", "invalid_cursor")

    def __init__(self, *, code: str | None = None, details: dict[str, str] | None = None) -> None:
        super().__init__(code=code, details=details)
        if self.code == "invalid_cursor":
            self.http_status = 400


class AuthenticationError(DomainError):
    http_status = 401
    _codes = ("auth_invalid", "invalid_credentials", "token_invalid")


class AuthorizationError(DomainError):
    http_status = 403
    _codes = ("forbidden", "unverified_phone", "self_report", "own_shop")


class NotFoundError(DomainError):
    http_status = 404
    _codes = ("not_found", "not_listed")


class ConflictError(DomainError):
    http_status = 409
    _codes = (
        "conflict",
        "duplicate_phone",
        "duplicate_report",
        "slug_taken",
        "duplicate_review",
        "claim_conflict",
        "appeal_open",
        "verification_pending",
        "appeal_cooldown",
    )


class BusinessRuleError(ConflictError):
    pass


class RateLimitError(DomainError):
    http_status = 429
    _codes = ("rate_limited", "daily_limit")

    def __init__(
        self,
        *,
        retry_after_seconds: int = 0,
        code: str | None = None,
        details: dict[str, str] | None = None,
    ) -> None:
        if retry_after_seconds < 0:
            raise ValueError("Retry delay cannot be negative")
        super().__init__(code=code, details=details)
        self.retry_after_seconds = retry_after_seconds


class UnavailableError(DomainError):
    http_status = 503
    _codes = ("unavailable",)
