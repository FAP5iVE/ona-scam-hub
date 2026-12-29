import pytest

from app.exceptions import (
    AuthenticationError,
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    DomainError,
    NotFoundError,
    RateLimitError,
    UnavailableError,
    ValidationDomainError,
)


@pytest.mark.parametrize(
    ("error_type", "status", "code"),
    [
        (DomainError, 500, "internal_error"),
        (ValidationDomainError, 422, "validation_error"),
        (AuthenticationError, 401, "auth_invalid"),
        (AuthorizationError, 403, "forbidden"),
        (NotFoundError, 404, "not_found"),
        (ConflictError, 409, "conflict"),
        (BusinessRuleError, 409, "conflict"),
        (RateLimitError, 429, "rate_limited"),
        (UnavailableError, 503, "unavailable"),
    ],
)
def test_domain_error_defaults(error_type: type[DomainError], status: int, code: str) -> None:
    error = error_type()
    assert (error.http_status, error.code) == (status, code)
    assert error.details is None
    assert error.message and str(error) == error.message
    with pytest.raises(ValueError, match="Unsupported error code"):
        error_type(code="unknown")


def test_cursor_error_has_its_own_status() -> None:
    error = ValidationDomainError(code="invalid_cursor")
    assert error.http_status == 400
    assert error.message == "This page reference is invalid. Start from the first page."


def test_only_structured_validation_hints_are_returned() -> None:
    hints = {"field": "value", "reason": "invalid_phone"}
    error = ValidationDomainError(details=hints)
    assert error.details == hints
    hints["input"] = "synthetic"
    assert error.details and "input" not in error.details
    for unsafe in (hints, {"reason": "raw input"}):
        with pytest.raises(ValueError, match="Only field and reason"):
            ValidationDomainError(details=unsafe)


def test_rate_limit_delay_cannot_be_negative() -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        RateLimitError(retry_after_seconds=-1)
