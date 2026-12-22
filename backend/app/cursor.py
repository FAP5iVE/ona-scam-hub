import base64
import binascii
import hmac
import json
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from struct import Struct

from pydantic import SecretStr

from app.exceptions import ValidationDomainError

_SORTS = {
    "recentFlags": "last_flagged_at desc,id desc",
    "myReports": "created_at desc,id desc",
    "myAppeals": "created_at desc,id desc",
    "listReviews": "created_at desc,id desc",
    "auditList": "occurred_at desc,id desc",
}
_VERSION = 1
_TIMESTAMP_ID = 1
_KEYSET = Struct("!BBqQ")
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MICROSECOND = timedelta(microseconds=1)
_MAX_ID = 2**63 - 1
_DIGEST_SIZE = 32
_ENCODED_LENGTH = ((_KEYSET.size + _DIGEST_SIZE) * 8 + 5) // 6


def _base64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class CursorCodec:
    """Bind a page to a contract operation and its effective filters, including owner scope."""

    def __init__(
        self,
        secret: SecretStr,
        *,
        operation: str,
        filters: Mapping[str, str | int | bool | None],
    ) -> None:
        if operation not in _SORTS or not secret.get_secret_value().strip():
            raise ValueError("Cursor signing requires a known operation and a key")
        # Filter values and actor scope stay out of the client-visible bytes.
        context = json.dumps(
            [operation, _SORTS[operation], dict(filters)], sort_keys=True, separators=(",", ":")
        )
        self._key = hmac.digest(
            secret.get_secret_value().encode(), b"ona:cursor\0" + context.encode(), "sha256"
        )

    def encode(self, timestamp: datetime, row_id: int) -> str:
        if (
            not isinstance(timestamp, datetime)
            or timestamp.utcoffset() is None
            or type(row_id) is not int
            or not 1 <= row_id <= _MAX_ID
        ):
            raise ValidationDomainError(code="invalid_cursor")
        try:
            micros = (timestamp.astimezone(UTC) - _EPOCH) // _MICROSECOND
        except OverflowError:
            raise ValidationDomainError(code="invalid_cursor") from None
        payload = _KEYSET.pack(_VERSION, _TIMESTAMP_ID, micros, row_id)
        return _base64(payload + hmac.digest(self._key, payload, "sha256"))

    def decode(self, cursor: str) -> tuple[datetime, int]:
        if not isinstance(cursor, str) or len(cursor) != _ENCODED_LENGTH:
            raise ValidationDomainError(code="invalid_cursor")
        try:
            raw = base64.b64decode(
                cursor + "=" * (-_ENCODED_LENGTH % 4), altchars=b"-_", validate=True
            )
        except (ValueError, binascii.Error):
            raise ValidationDomainError(code="invalid_cursor") from None
        if len(raw) != _KEYSET.size + _DIGEST_SIZE or _base64(raw) != cursor:
            raise ValidationDomainError(code="invalid_cursor")
        payload, signature = raw[: _KEYSET.size], raw[_KEYSET.size :]
        if not hmac.compare_digest(signature, hmac.digest(self._key, payload, "sha256")):
            raise ValidationDomainError(code="invalid_cursor")
        version, kind, micros, row_id = _KEYSET.unpack(payload)
        if version != _VERSION or kind != _TIMESTAMP_ID or not 1 <= row_id <= _MAX_ID:
            raise ValidationDomainError(code="invalid_cursor")
        try:
            return _EPOCH + timedelta(microseconds=micros), row_id
        except OverflowError:
            raise ValidationDomainError(code="invalid_cursor") from None
