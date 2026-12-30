from typing import Any

from app.schemas.errors import ErrorEnvelope

_REQUEST_ID = {"required": True, "schema": {"type": "string", "minLength": 1}}
_NO_STORE = {"required": True, "schema": {"type": "string", "const": "no-store"}}
_RETRY_AFTER = {"required": True, "schema": {"type": "string", "pattern": "^[0-9]+$"}}


def responses_for(
    success: int, *additional_errors: int, no_store: bool = False
) -> dict[int | str, dict[str, Any]]:
    result: dict[int | str, dict[str, Any]] = {
        success: {
            "headers": {
                "X-Request-ID": _REQUEST_ID,
                **({"Cache-Control": _NO_STORE} if no_store else {}),
            },
        }
    }
    for status in (500, 503, *additional_errors):
        headers = {"X-Request-ID": _REQUEST_ID, "Cache-Control": _NO_STORE}
        if status == 429:
            headers["Retry-After"] = _RETRY_AFTER
        result[status] = {"model": ErrorEnvelope, "headers": headers}
    return result
