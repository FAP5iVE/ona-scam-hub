import hmac

from app.domain.enums import IdentifierType


def lookup_key(type: str, normalized: str, hmac_key: str | bytes) -> bytes:
    """Match pgcrypto's HMAC over the UTF-8 type and canonical value."""
    if not normalized or not hmac_key:
        raise ValueError("Missing canonical value or lookup key material")
    key = hmac_key.encode() if isinstance(hmac_key, str) else hmac_key
    message = f"{IdentifierType(type)}:{normalized}".encode()
    return hmac.digest(key, message, "sha256")
