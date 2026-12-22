from datetime import UTC, datetime, timedelta, timezone
from secrets import token_hex

import pytest
from pydantic import SecretStr

from app import cursor
from app.cursor import CursorCodec
from app.exceptions import ValidationDomainError

_INSTANT = datetime(2026, 12, 10, 9, 45, 0, 123456, tzinfo=timezone(timedelta(hours=2)))


@pytest.fixture
def key() -> SecretStr:
    return SecretStr(token_hex(32))


@pytest.fixture
def reports(key: SecretStr) -> CursorCodec:
    return CursorCodec(key, operation="myReports", filters={"actor_id": 5})


def test_cursor_preserves_microseconds_and_bigint_tie_breaker(key: SecretStr) -> None:
    writer = CursorCodec(key, operation="auditList", filters={"actor_id": 7, "action": "insert"})
    reader = CursorCodec(key, operation="auditList", filters={"action": "insert", "actor_id": 7})
    encoded = writer.encode(_INSTANT, 2**63 - 1)
    timestamp, row_id = reader.decode(encoded)
    assert timestamp == _INSTANT and timestamp.tzinfo == UTC
    assert row_id == 2**63 - 1
    assert encoded != writer.encode(_INSTANT, row_id - 1)


def test_cursor_rejects_another_operation_owner_filter_sort_or_key(
    key: SecretStr, reports: CursorCodec, monkeypatch: pytest.MonkeyPatch
) -> None:
    encoded = reports.encode(_INSTANT, 1)
    monkeypatch.setitem(cursor._SORTS, "myReports", "changed")
    with pytest.raises(ValidationDomainError):
        CursorCodec(key, operation="myReports", filters={"actor_id": 5}).decode(encoded)
    monkeypatch.undo()
    for other in (
        CursorCodec(key, operation="myAppeals", filters={"actor_id": 5}),
        CursorCodec(key, operation="myReports", filters={"actor_id": 6}),
        CursorCodec(key, operation="myReports", filters={"actor_id": 5, "state": "open"}),
        CursorCodec(SecretStr(token_hex(32)), operation="myReports", filters={"actor_id": 5}),
    ):
        with pytest.raises(ValidationDomainError, match="page reference"):
            other.decode(encoded)


def test_rejects_missing_key_or_unknown_operation(key: SecretStr) -> None:
    with pytest.raises(ValueError):
        CursorCodec(SecretStr(""), operation="auditList", filters={})
    with pytest.raises(ValueError):
        CursorCodec(key, operation="unknown", filters={})


@pytest.mark.parametrize("row_id", [False, True, -1, 0, 2**63, "1"])
def test_row_id_must_be_a_positive_bigint(reports: CursorCodec, row_id: object) -> None:
    with pytest.raises(ValidationDomainError):
        reports.encode(_INSTANT, row_id)


def test_rejects_ambiguous_or_out_of_range_dates(reports: CursorCodec) -> None:
    for invalid in (
        _INSTANT.replace(tzinfo=None),
        datetime.min.replace(tzinfo=timezone(timedelta(hours=1))),
    ):
        with pytest.raises(ValidationDomainError):
            reports.encode(invalid, 1)


def test_invalid_cursor_always_returns_the_contract_error(reports: CursorCodec) -> None:
    encoded = reports.encode(_INSTANT, 3)
    changed = ("A" if encoded[0] != "A" else "B") + encoded[1:]
    for invalid in (
        None,
        b"bytes",
        "",
        encoded[:-1],
        encoded + "=",
        "?" * len(encoded),
        "é" * len(encoded),
        "B" * len(encoded),
        changed,
    ):
        with pytest.raises(ValidationDomainError) as error:
            reports.decode(invalid)
        assert error.value.code == "invalid_cursor"
        assert error.value.http_status == 400
        assert error.value.details is None


@pytest.mark.parametrize("field", ["_VERSION", "_TIMESTAMP_ID"])
def test_signed_cursor_with_incompatible_schema_is_invalid(
    reports: CursorCodec, field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    encoded = reports.encode(_INSTANT, 3)
    monkeypatch.setattr(cursor, field, 2)
    with pytest.raises(ValidationDomainError):
        reports.decode(encoded)


def test_cursor_beyond_the_datetime_range_is_invalid(
    reports: CursorCodec, monkeypatch: pytest.MonkeyPatch
) -> None:
    encoded = reports.encode(datetime.max.replace(tzinfo=UTC), 3)
    monkeypatch.setattr(cursor, "_EPOCH", cursor._EPOCH + timedelta(days=1))
    with pytest.raises(ValidationDomainError):
        reports.decode(encoded)
