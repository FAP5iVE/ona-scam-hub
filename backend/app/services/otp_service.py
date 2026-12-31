from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hmac import compare_digest, digest
from secrets import randbelow, token_bytes
from typing import Literal

from psycopg import AsyncConnection

from app.config import Settings
from app.domain.enums import IdentifierType
from app.domain.keys import lookup_key
from app.domain.normalization import normalize
from app.repositories.otp import OtpRepository, OtpScope
from app.repositories.users import Account, UsersRepository
from app.security.otp_sender import synthetic_phone

_NONCE_BYTES = 16
OtpFailure = Literal["otp_wrong", "otp_expired", "otp_locked"]


@dataclass(frozen=True, slots=True)
class OtpDelivery:
    phone: str = field(repr=False)
    code: str = field(repr=False)


def _code_digest(
    secret: bytes, user_id: int, subject_key: bytes, nonce: bytes, code: str, scope: OtpScope
) -> bytes:
    payload = (
        f"ona:otp:{scope}:v1\0".encode() + user_id.to_bytes(8) + subject_key + nonce + code.encode()
    )
    return nonce + digest(secret, payload, "sha256")


async def issue_registration_otp(
    connection: AsyncConnection, phone: str, settings: Settings
) -> OtpDelivery | None:
    canonical = normalize(IdentifierType.PHONE, phone).normalized_value
    if not synthetic_phone(canonical):
        return None
    # Both issuance and verification take the user lock before the proof row.
    account = await UsersRepository(connection).lock_by_phone(canonical)
    if account is None or not account.is_active or account.phone_verified:
        return None

    return await issue_scoped_otp(connection, account.id, canonical, settings, "registration")


async def issue_scoped_otp(
    connection: AsyncConnection,
    user_id: int,
    canonical: str,
    settings: Settings,
    scope: OtpScope,
) -> OtpDelivery | None:
    """Issue proof for a canonical phone under the caller's user-row lock."""
    if not synthetic_phone(canonical):
        return None
    proofs = OtpRepository(connection)
    policy = await proofs.policy()
    secret = settings.IDENTIFIER_HMAC_KEY.get_secret_value().encode()
    subject_key = lookup_key(IdentifierType.PHONE, canonical, secret)
    previous = await proofs.latest(user_id, subject_key, scope)
    now = datetime.now(UTC)
    if previous is not None and previous.closed_reason is None:
        await proofs.update_attempts(previous.id, previous.attempts, now, "invalidated")
    code = f"{randbelow(1_000_000):06d}"
    if previous is not None:
        old_nonce = previous.code_hash[:_NONCE_BYTES]
        while compare_digest(
            previous.code_hash, _code_digest(secret, user_id, subject_key, old_nonce, code, scope)
        ):
            code = f"{randbelow(1_000_000):06d}"
    fingerprint = _code_digest(secret, user_id, subject_key, token_bytes(_NONCE_BYTES), code, scope)
    await proofs.issue(
        user_id, subject_key, fingerprint, now, now + timedelta(seconds=policy.ttl_seconds), scope
    )
    return OtpDelivery(canonical, code)


async def verify_registration_otp(
    connection: AsyncConnection, account: Account, code: str, settings: Settings
) -> Account | OtpFailure:
    """Verify under the caller's user-row lock and retain failed attempts for commit."""
    canonical = account.phone_normalized
    if canonical is None or not synthetic_phone(canonical):
        return "otp_wrong"

    failure = await verify_scoped_otp(
        connection, account.id, canonical, code, settings, "registration"
    )
    if failure is not None:
        return failure
    return await UsersRepository(connection).verify_phone(account.id)


async def verify_scoped_otp(
    connection: AsyncConnection,
    user_id: int,
    canonical: str,
    code: str,
    settings: Settings,
    scope: OtpScope,
) -> OtpFailure | None:
    """Consume a scoped proof or return a failure so the caller commits failed attempts."""
    if not synthetic_phone(canonical):
        return "otp_wrong"
    secret = settings.IDENTIFIER_HMAC_KEY.get_secret_value().encode()
    subject_key = lookup_key(IdentifierType.PHONE, canonical, secret)
    proofs = OtpRepository(connection)
    proof = await proofs.latest(user_id, subject_key, scope)
    if proof is None:
        return "otp_wrong"
    if proof.closed_reason == "locked":
        return "otp_locked"
    if proof.closed_reason == "expired":
        return "otp_expired"
    if proof.closed_reason is not None:
        return "otp_wrong"

    now = datetime.now(UTC)
    if proof.expires_at <= now:
        await proofs.update_attempts(proof.id, proof.attempts, now, "expired")
        return "otp_expired"

    limit = (await proofs.policy()).max_attempts
    if proof.attempts >= limit:
        await proofs.update_attempts(proof.id, proof.attempts, now, "locked")
        return "otp_locked"

    nonce = proof.code_hash[:_NONCE_BYTES]
    if not compare_digest(
        proof.code_hash, _code_digest(secret, user_id, subject_key, nonce, code, scope)
    ):
        attempts = proof.attempts + 1
        if attempts >= limit:
            await proofs.update_attempts(proof.id, attempts, now, "locked")
            return "otp_locked"
        await proofs.update_attempts(proof.id, attempts, now, None)
        return "otp_wrong"

    await proofs.update_attempts(proof.id, proof.attempts, now, "consumed")
    return None
