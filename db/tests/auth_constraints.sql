BEGIN;

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000990', 'synthetic-hash')
RETURNING id AS first_user \gset

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000991', 'synthetic-hash')
RETURNING id AS second_user \gset

INSERT INTO public.otp_codes (user_id, scope, subject_key, code_hash, created_at, expires_at)
VALUES (:first_user, 'registration', '\x0101', '\x0201', now() - interval '2 minutes', now() - interval '1 minute')
RETURNING id AS elapsed_code \gset

CREATE FUNCTION pg_temp.reject_otp(
    reason text, expected_state text, expected_constraint text, owner_id bigint,
    proof_scope text DEFAULT 'registration', subject bytea DEFAULT '\x0101',
    hash_value bytea DEFAULT '\x0202', tries integer DEFAULT 0,
    expiry timestamptz DEFAULT now() + interval '5 minutes',
    closure timestamptz DEFAULT NULL, closure_reason text DEFAULT NULL
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.otp_codes (
        user_id, scope, subject_key, code_hash, attempts, expires_at, closed_at, closed_reason
    ) VALUES (owner_id, proof_scope, subject, hash_value, tries, expiry, closure, closure_reason);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN unique_violation OR check_violation OR foreign_key_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE = expected_state AND rejected_by = expected_constraint
        THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_otp('second open OTP even after expiry', '23505', 'uq_otp_codes_open_proof', :first_user);
SELECT pg_temp.reject_otp('OTP for an unknown user', '23503', 'fk_otp_codes_user', -1);
SELECT pg_temp.reject_otp('OTP with unknown scope', '23514', 'ck_otp_codes_scope',
    :first_user, proof_scope => 'login');
SELECT pg_temp.reject_otp('OTP with an empty subject key', '23514', 'ck_otp_codes_subject_key',
    :first_user, subject => '\x');
SELECT pg_temp.reject_otp('OTP with an empty code hash', '23514', 'ck_otp_codes_code_hash',
    :first_user, hash_value => '\x');
SELECT pg_temp.reject_otp('OTP with negative attempts', '23514', 'ck_otp_codes_attempts',
    :first_user, tries => -1);
SELECT pg_temp.reject_otp('OTP expiring at creation', '23514', 'ck_otp_codes_expiry',
    :first_user, expiry => now());
SELECT pg_temp.reject_otp('OTP with only a closure timestamp', '23514', 'ck_otp_codes_closure',
    :first_user, closure => now());
SELECT pg_temp.reject_otp('OTP with only a closure reason', '23514', 'ck_otp_codes_closure',
    :first_user, closure_reason => 'expired');
SELECT pg_temp.reject_otp('OTP with unknown closure reason', '23514', 'ck_otp_codes_closed_reason',
    :first_user, closure => now(), closure_reason => 'finished');

UPDATE public.otp_codes SET closed_at = now(), closed_reason = 'expired' WHERE id = :elapsed_code;

WITH issued AS (
    INSERT INTO public.otp_codes (user_id, scope, subject_key, code_hash, expires_at)
    VALUES
        (:first_user, 'registration', '\x0101', '\x0202', now() + interval '5 minutes'),
        (:first_user, 'appeal', '\x0101', '\x0203', now() + interval '5 minutes'),
        (:first_user, 'registration', '\x0102', '\x0204', now() + interval '5 minutes'),
        (:second_user, 'registration', '\x0101', '\x0205', now() + interval '5 minutes')
    RETURNING id, attempts, created_at, closed_at, closed_reason
)
SELECT CASE WHEN count(*) = 4 AND bool_and(
        attempts = 0 AND created_at = now() AND closed_at IS NULL AND closed_reason IS NULL
    )
    THEN 'PASS: closing an OTP allows a replacement and each user, scope and subject has its own slot'
    ELSE 'FAIL: closing an OTP allows a replacement and each user, scope and subject has its own slot' END
FROM issued;

INSERT INTO public.refresh_tokens (user_id, family_id, token_hash, expires_at)
VALUES (:first_user, '00000000-0000-4000-8000-000000000001', '\x0301', now() + interval '1 day')
RETURNING id AS initial_token \gset

CREATE FUNCTION pg_temp.reject_refresh(
    reason text, expected_state text, expected_constraint text, owner_id bigint,
    hash_value bytea DEFAULT '\x0302', expiry timestamptz DEFAULT now() + interval '1 day',
    replacement bigint DEFAULT NULL
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.refresh_tokens (user_id, family_id, token_hash, expires_at, replacement_id)
    VALUES (owner_id, '00000000-0000-4000-8000-000000000002', hash_value, expiry, replacement);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN unique_violation OR check_violation OR foreign_key_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE = expected_state AND rejected_by = expected_constraint
        THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_refresh('duplicate token hash in another user and family', '23505', 'uq_refresh_tokens_hash',
    :second_user, hash_value => '\x0301');
SELECT pg_temp.reject_refresh('refresh token for an unknown user', '23503', 'fk_refresh_tokens_user', -1);
SELECT pg_temp.reject_refresh('empty refresh token hash', '23514', 'ck_refresh_tokens_hash',
    :first_user, hash_value => '\x');
SELECT pg_temp.reject_refresh('refresh token expiring at issuance', '23514', 'ck_refresh_tokens_expiry',
    :first_user, expiry => now());
SELECT pg_temp.reject_refresh('refresh token pointing to a missing replacement', '23503',
    'fk_refresh_tokens_replacement', :first_user, replacement => -1);

SELECT CASE WHEN issued_at = now() AND rotated_at IS NULL AND revoked_at IS NULL AND replacement_id IS NULL
    THEN 'PASS: a refresh token starts without rotation, revocation or replacement'
    ELSE 'FAIL: a refresh token starts without rotation, revocation or replacement' END
FROM public.refresh_tokens WHERE id = :initial_token;

WITH replacement AS (
    INSERT INTO public.refresh_tokens (user_id, family_id, token_hash, expires_at)
    VALUES (:first_user, '00000000-0000-4000-8000-000000000001', '\x0302', now() + interval '1 day')
    RETURNING id
), rotation AS (
    UPDATE public.refresh_tokens
    SET rotated_at = now(), replacement_id = replacement.id
    FROM replacement
    WHERE public.refresh_tokens.id = :initial_token
    RETURNING rotated_at, replacement_id
)
SELECT CASE WHEN count(*) = 1 AND bool_and(rotated_at = now() AND replacement_id IS NOT NULL)
    THEN 'PASS: a rotated refresh token can reference a replacement in its family'
    ELSE 'FAIL: a rotated refresh token can reference a replacement in its family' END
FROM rotation;

SELECT pg_temp.reject_refresh('duplicate token hash after rotation', '23505', 'uq_refresh_tokens_hash',
    :second_user, hash_value => '\x0301');

ROLLBACK;
