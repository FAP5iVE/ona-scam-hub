import pytest

from app.domain.enums import IdentifierType
from app.domain.keys import lookup_key


def test_key_matches_independent_utf8_hmac_vector() -> None:
    expected = bytes.fromhex("2de64980d2641ed5ea7a7ec3a1e4723529c42f1a14ce35ea89e222302a7ddb1f")
    assert lookup_key(IdentifierType.EMAIL, "fixture@example.test", "vector-only") == expected
    assert lookup_key("email", "fixture@example.test", b"vector-only") == expected


@pytest.mark.parametrize(("value", "key"), [("", "vector-only"), ("example.test", b"")])
def test_incomplete_key_input_is_rejected(value: str, key: str | bytes) -> None:
    with pytest.raises(ValueError, match="Missing"):
        lookup_key("website", value, key)
