BEGIN;

WITH registered AS (
    INSERT INTO public.users (phone_normalized, password_hash)
    VALUES ('+265000000998', 'synthetic-hash') RETURNING *
)
SELECT CASE WHEN id IS NOT NULL AND role = 'reporter' AND is_active
        AND phone_verified_at IS NULL AND deleted_at IS NULL
        AND created_at = now() AND updated_at = now()
    THEN 'PASS: a new reporter starts active and unverified'
    ELSE 'FAIL: a new reporter starts active and unverified' END
FROM registered;

-- Match the expected SQLSTATE and the actual column or constraint for each failed insert.
CREATE FUNCTION pg_temp.reject_user(
    reason text, expected text,
    user_id bigint DEFAULT nextval(pg_get_serial_sequence('public.users', 'id')::regclass),
    user_role text DEFAULT 'reporter',
    phone text DEFAULT '+265000000999',
    hash_value text DEFAULT 'synthetic-hash',
    verified timestamptz DEFAULT NULL,
    active boolean DEFAULT true,
    deleted timestamptz DEFAULT NULL,
    created timestamptz DEFAULT now(),
    updated timestamptz DEFAULT now()
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    INSERT INTO public.users (
        id, role, phone_normalized, password_hash, phone_verified_at, is_active, deleted_at, created_at, updated_at
    ) OVERRIDING SYSTEM VALUE
    VALUES (user_id, user_role, phone, hash_value, verified, active, deleted, created, updated);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

-- 23502 not_null_violation on each mandatory column.
SELECT pg_temp.reject_user('null id', '23502 id', user_id => NULL);
SELECT pg_temp.reject_user('null role', '23502 role', user_role => NULL);
SELECT pg_temp.reject_user('null activity', '23502 is_active', active => NULL);
SELECT pg_temp.reject_user('null creation time', '23502 created_at', created => NULL);
SELECT pg_temp.reject_user('null update time', '23502 updated_at', updated => NULL);

-- 23505 unique_violation on pk_users_id or uq_users_phone_normalized.
SELECT pg_temp.reject_user('duplicate id', '23505 pk_users_id', user_id => id)
FROM public.users WHERE phone_normalized = '+265000000998';
SELECT pg_temp.reject_user('duplicate active phone', '23505 uq_users_phone_normalized', phone => '+265000000998');
SELECT pg_temp.reject_user('inactive duplicate', '23505 uq_users_phone_normalized',
    phone => '+265000000998', active => false);

-- 23514 check_violation on ck_users_role, ck_users_phone or ck_users_retained.
SELECT pg_temp.reject_user('unknown role', '23514 ck_users_role', user_role => 'visitor');
SELECT pg_temp.reject_user('missing country code', '23514 ck_users_phone', phone => '000000999');
SELECT pg_temp.reject_user('short phone', '23514 ck_users_phone', phone => '+26500000099');
SELECT pg_temp.reject_user('long phone', '23514 ck_users_phone', phone => '+2650000009999');
SELECT pg_temp.reject_user('non-ASCII digit', '23514 ck_users_phone', phone => U&'+26500000099\0669');
SELECT pg_temp.reject_user('missing phone', '23514 ck_users_retained', phone => NULL);
SELECT pg_temp.reject_user('missing password hash', '23514 ck_users_retained', hash_value => NULL);
SELECT pg_temp.reject_user('empty password hash', '23514 ck_users_retained', hash_value => '');
SELECT pg_temp.reject_user('whitespace hash on inactive account', '23514 ck_users_retained',
    active => false, hash_value => E' \t\n');

-- 23514 check_violation on ck_users_phone_verified.
SELECT pg_temp.reject_user('verification before registration', '23514 ck_users_phone_verified',
    verified => now() - interval '1 second');
SELECT pg_temp.reject_user('verification without phone', '23514 ck_users_phone_verified',
    phone => NULL, verified => now());

-- 23514 check_violation on ck_users_deleted for each forbidden remnant.
SELECT pg_temp.reject_user('active deleted row', '23514 ck_users_deleted',
    deleted => now(), phone => NULL, hash_value => NULL);
SELECT pg_temp.reject_user('deleted row with phone', '23514 ck_users_deleted',
    deleted => now(), active => false, hash_value => NULL);
SELECT pg_temp.reject_user('deleted row with hash', '23514 ck_users_deleted',
    deleted => now(), active => false, phone => NULL);
SELECT pg_temp.reject_user('deleted row with verification', '23514 ck_users_deleted',
    deleted => now(), active => false, phone => NULL, hash_value => NULL, verified => now());
SELECT pg_temp.reject_user('deleted row with all credentials', '23514 ck_users_deleted',
    deleted => now(), active => false, verified => now());

WITH disabled AS (
    UPDATE public.users SET role = 'merchant', is_active = false, phone_verified_at = created_at,
        updated_at = '-infinity'
    WHERE phone_normalized = '+265000000998' RETURNING *
)
SELECT CASE WHEN count(*) = 1 AND bool_and(updated_at = statement_timestamp() AND phone_verified_at = created_at)
    THEN 'PASS: verification can coincide with creation and updates use statement time'
    ELSE 'FAIL: verification can coincide with creation and updates use statement time' END
FROM disabled;

-- 23505 unique_violation on uq_users_phone_normalized even after deactivation.
SELECT pg_temp.reject_user('phone held by inactive account', '23505 uq_users_phone_normalized',
    phone => '+265000000998');

WITH retained AS (
    SELECT id, role FROM public.users WHERE phone_normalized = '+265000000998'
), removed AS (
    UPDATE public.users SET deleted_at = now(), phone_normalized = NULL, password_hash = NULL,
        phone_verified_at = NULL WHERE phone_normalized = '+265000000998' RETURNING id, role
)
SELECT CASE WHEN count(*) = 1 THEN 'PASS: deletion preserves the account id and role'
    ELSE 'FAIL: deletion preserves the account id and role' END
FROM retained JOIN removed USING (id, role);

WITH replacement AS (
    INSERT INTO public.users (phone_normalized, password_hash, role)
    VALUES ('+265000000998', 'synthetic-hash', 'moderator') RETURNING id
)
SELECT CASE WHEN count(*) = 1 THEN 'PASS: deletion releases the phone'
    ELSE 'FAIL: deletion releases the phone' END FROM replacement;

ROLLBACK;
