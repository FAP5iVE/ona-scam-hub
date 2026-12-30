from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.domain.enums import IdentifierType
from app.domain.normalization import normalize
from app.exceptions import ValidationDomainError

_MIN_LENGTH = 12
_MAX_LENGTH = 128
_MAX_LOGIN_LENGTH = 4096
_HASHER = PasswordHasher()
# Generated at the same cost as a real hash from a discarded random value.
_DUMMY_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$ku8UauwzTfJMJCDS3tqMLQ$"
    "iQmNRIzejOxBkMslLswNRHJrVmzAPX5VCP70/XcF6XU"
)


def validate_password(password: str, canonical_phone: str) -> None:
    if not _MIN_LENGTH <= len(password) <= _MAX_LENGTH:
        raise ValidationDomainError(details={"field": "password", "reason": "invalid_length"})
    try:
        as_phone = normalize(IdentifierType.PHONE, password).normalized_value
    except ValidationDomainError:
        return
    if as_phone == canonical_phone:
        raise ValidationDomainError(details={"field": "password", "reason": "matches_phone"})


def hash_password(password: str) -> str:
    return _HASHER.hash(password)


def _verify_dummy(password: str) -> None:
    try:
        _HASHER.verify(_DUMMY_HASH, password)
    except VerifyMismatchError:
        return


def verify_password(password: str, encoded: str | None) -> bool:
    if len(password) > _MAX_LOGIN_LENGTH:
        _verify_dummy("")
        return False
    if encoded is None:
        _verify_dummy(password)
        return False
    try:
        return _HASHER.verify(encoded, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        _verify_dummy(password)
        return False


def needs_rehash(encoded: str) -> bool:
    return _HASHER.check_needs_rehash(encoded)
