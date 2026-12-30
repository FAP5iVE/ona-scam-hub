import pytest

from app.exceptions import ValidationDomainError
from app.security.passwords import hash_password, needs_rehash, validate_password, verify_password


def test_password_hashing_and_uniform_unavailable_hash_path() -> None:
    phrase = "synthetic password with Unicode å"
    encoded = hash_password(phrase)
    assert encoded != phrase
    assert verify_password(phrase, encoded)
    assert not verify_password(phrase + " ", encoded)
    assert not verify_password(phrase, None)
    assert not verify_password(phrase, "invalid encoded password")
    assert not verify_password("x" * 4097, encoded)
    assert not needs_rehash(encoded)


def test_phone_formats_can_identify_a_disallowed_password() -> None:
    canonical = "+265000000103"
    with pytest.raises(ValidationDomainError) as denied:
        validate_password("+265 (000) 000 103", canonical)
    assert denied.value.details == {"field": "password", "reason": "matches_phone"}
    validate_password("a long passphrase for tests", canonical)
