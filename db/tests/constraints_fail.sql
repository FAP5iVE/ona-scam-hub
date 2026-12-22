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

BEGIN;

-- Opaque test bytes exercise the storage constraints without a seed key.
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('website', 'claim.example.test', decode(repeat('ab', 32), 'hex'))
RETURNING id AS probe_identifier \gset

INSERT INTO public.users (phone_normalized, password_hash) VALUES ('+265000000996', 'synthetic-hash')
RETURNING id AS first_user \gset
INSERT INTO public.users (phone_normalized, password_hash) VALUES ('+265000000997', 'synthetic-hash')
RETURNING id AS second_user \gset

SELECT CASE WHEN status = 'UNKNOWN' AND cycle = 1 AND report_count = 0 AND NOT anomaly_hold
        AND last_flagged_at IS NULL AND locked_at IS NULL AND locked_by IS NULL
        AND status_changed_at = now() AND created_at = now() AND updated_at = now()
    THEN 'PASS: a new identifier starts unknown in its first cycle'
    ELSE 'FAIL: a new identifier starts unknown in its first cycle' END
FROM public.identifiers WHERE id = :probe_identifier;

-- Only a failure with the specified SQLSTATE and constraint or column counts.
CREATE FUNCTION pg_temp.reject_identifier(
    reason text, expected text,
    identifier_id bigint DEFAULT nextval(pg_get_serial_sequence('public.identifiers', 'id')::regclass),
    kind text DEFAULT 'website',
    canonical text DEFAULT 'other.example.test',
    lookup bytea DEFAULT decode(repeat('cd', 32), 'hex'),
    state text DEFAULT 'UNKNOWN',
    current_cycle integer DEFAULT 1,
    reports integer DEFAULT 0,
    hold boolean DEFAULT false,
    changed timestamptz DEFAULT now(),
    locker bigint DEFAULT NULL,
    locked timestamptz DEFAULT NULL,
    created timestamptz DEFAULT now(),
    updated timestamptz DEFAULT now()
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    INSERT INTO public.identifiers (
        id, type, normalized_value, lookup_key, status, cycle, report_count, anomaly_hold,
        status_changed_at, locked_by, locked_at, created_at, updated_at
    ) OVERRIDING SYSTEM VALUE VALUES (
        identifier_id, kind, canonical, lookup, state, current_cycle, reports, hold,
        changed, locker, locked, created, updated
    );
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

-- 23502 not_null_violation on each mandatory identifier column.
SELECT pg_temp.reject_identifier('null identifier id', '23502 id', identifier_id => NULL);
SELECT pg_temp.reject_identifier('null type', '23502 type', kind => NULL);
SELECT pg_temp.reject_identifier('null canonical value', '23502 normalized_value', canonical => NULL);
SELECT pg_temp.reject_identifier('null lookup key', '23502 lookup_key', lookup => NULL);
SELECT pg_temp.reject_identifier('null identifier status', '23502 status', state => NULL);
SELECT pg_temp.reject_identifier('null cycle', '23502 cycle', current_cycle => NULL);
SELECT pg_temp.reject_identifier('null report count', '23502 report_count', reports => NULL);
SELECT pg_temp.reject_identifier('null anomaly hold', '23502 anomaly_hold', hold => NULL);
SELECT pg_temp.reject_identifier('null transition time', '23502 status_changed_at', changed => NULL);
SELECT pg_temp.reject_identifier('null identifier creation time', '23502 created_at', created => NULL);
SELECT pg_temp.reject_identifier('null identifier update time', '23502 updated_at', updated => NULL);

-- 23505 unique_violation on the primary key or lookup key.
SELECT pg_temp.reject_identifier('duplicate id', '23505 pk_identifiers_id', identifier_id => :probe_identifier);
SELECT pg_temp.reject_identifier('duplicate key', '23505 uq_identifiers_lookup_key',
    lookup => decode(repeat('ab', 32), 'hex'));

-- 23514 check_violation for the named identifier field or lock pair.
SELECT pg_temp.reject_identifier('unknown type', '23514 ck_identifiers_type', kind => 'domain');
SELECT pg_temp.reject_identifier('empty value', '23514 ck_identifiers_normalized_value', canonical => '');
SELECT pg_temp.reject_identifier('long value', '23514 ck_identifiers_normalized_value', canonical => repeat('x', 513));
SELECT pg_temp.reject_identifier('short key', '23514 ck_identifiers_lookup_key', lookup => decode(repeat('ab', 31), 'hex'));
SELECT pg_temp.reject_identifier('long key', '23514 ck_identifiers_lookup_key', lookup => decode(repeat('ab', 33), 'hex'));
SELECT pg_temp.reject_identifier('unknown status', '23514 ck_identifiers_status', state => 'pending');
SELECT pg_temp.reject_identifier('zero cycle', '23514 ck_identifiers_cycle', current_cycle => 0);
SELECT pg_temp.reject_identifier('negative count', '23514 ck_identifiers_report_count', reports => -1);
SELECT pg_temp.reject_identifier('lock without time', '23514 ck_identifiers_lock', locker => :first_user);
SELECT pg_temp.reject_identifier('lock without user', '23514 ck_identifiers_lock', locked => now());
-- 23503 foreign_key_violation for a missing lock owner.
SELECT pg_temp.reject_identifier('unknown lock owner', '23503 fk_identifiers_locked_by', locker => -1, locked => now());

UPDATE public.identifiers SET locked_by = :first_user, locked_at = now(), updated_at = '-infinity',
    status = 'HIGH_RISK' WHERE id = :probe_identifier
RETURNING CASE WHEN updated_at = statement_timestamp() AND locked_by = :first_user AND locked_at = now()
    THEN 'PASS: paired lock sets the update time' ELSE 'FAIL: paired lock sets the update time' END;

CREATE FUNCTION pg_temp.reject_claim(
    reason text, expected text, identifier bigint, claimant bigint,
    claim_id bigint DEFAULT nextval(pg_get_serial_sequence('public.identifier_claims', 'id')::regclass),
    state text DEFAULT 'pending',
    verified timestamptz DEFAULT NULL,
    revoked timestamptz DEFAULT NULL,
    created timestamptz DEFAULT now(),
    updated timestamptz DEFAULT now()
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    INSERT INTO public.identifier_claims (
        id, identifier_id, user_id, status, verified_at, revoked_at, created_at, updated_at
    ) OVERRIDING SYSTEM VALUE VALUES (
        claim_id, identifier, claimant, state, verified, revoked, created, updated
    );
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

-- 23502 not_null_violation on each mandatory claim column.
SELECT pg_temp.reject_claim('null claim id', '23502 id', :probe_identifier, :first_user, claim_id => NULL);
SELECT pg_temp.reject_claim('null identifier', '23502 identifier_id', NULL, :first_user);
SELECT pg_temp.reject_claim('null claimant', '23502 user_id', :probe_identifier, NULL);
SELECT pg_temp.reject_claim('null claim status', '23502 status', :probe_identifier, :first_user, state => NULL);
SELECT pg_temp.reject_claim('null claim creation', '23502 created_at', :probe_identifier, :first_user, created => NULL);
SELECT pg_temp.reject_claim('null claim update', '23502 updated_at', :probe_identifier, :first_user, updated => NULL);
-- 23503 foreign_key_violation on the identifier or claimant.
SELECT pg_temp.reject_claim('missing identifier', '23503 fk_identifier_claims_identifier', -1, :first_user);
SELECT pg_temp.reject_claim('missing claimant', '23503 fk_identifier_claims_user', :probe_identifier, -1);

-- 23514 check_violation on claim status, its timestamps or their chronology.
SELECT pg_temp.reject_claim(reason, '23514 ' || expected, :probe_identifier, :first_user,
    state => state, verified => verified, revoked => revoked)
FROM (VALUES
    ('unknown claim status', 'accepted', NULL, NULL, 'ck_identifier_claims_status'),
    ('pending with verification', 'pending', now(), NULL, 'ck_identifier_claims_timestamps'),
    ('pending with revocation', 'pending', NULL, now(), 'ck_identifier_claims_timestamps'),
    ('verified without time', 'verified', NULL, NULL, 'ck_identifier_claims_timestamps'),
    ('verified with revocation', 'verified', now(), now(), 'ck_identifier_claims_timestamps'),
    ('revoked without time', 'revoked', now(), NULL, 'ck_identifier_claims_timestamps'),
    ('early verification', 'verified', now() - interval '1 second', NULL, 'ck_identifier_claims_chronology'),
    ('early revocation', 'revoked', NULL, now() - interval '1 second', 'ck_identifier_claims_chronology'),
    ('reversed dates', 'revoked', now() + interval '1 second', now(), 'ck_identifier_claims_chronology')
) AS cases(reason, state, verified, revoked, expected);

INSERT INTO public.identifier_claims (identifier_id, user_id) VALUES (:probe_identifier, :first_user)
RETURNING id AS first_claim \gset
SELECT CASE WHEN status = 'pending' AND verified_at IS NULL AND revoked_at IS NULL
        AND created_at = now() AND updated_at = now()
    THEN 'PASS: a new claim starts pending' ELSE 'FAIL: a new claim starts pending' END
FROM public.identifier_claims WHERE id = :first_claim;

-- 23505 unique_violation on the primary key, active pair or sole verified owner.
SELECT pg_temp.reject_claim('duplicate claim id', '23505 pk_identifier_claims_id',
    :probe_identifier, :second_user, claim_id => :first_claim);
SELECT pg_temp.reject_claim('second pending claim', '23505 uq_identifier_claims_active',
    :probe_identifier, :first_user);
SELECT pg_temp.reject_claim('verified beside pending', '23505 uq_identifier_claims_active',
    :probe_identifier, :first_user, state => 'verified', verified => now());

UPDATE public.identifier_claims SET status = 'verified', verified_at = now(), updated_at = '-infinity'
WHERE id = :first_claim
RETURNING CASE WHEN updated_at = statement_timestamp() AND verified_at = now()
    THEN 'PASS: verification stamps the update' ELSE 'FAIL: verification stamps the update' END;

SELECT pg_temp.reject_claim('pending beside verified', '23505 uq_identifier_claims_active',
    :probe_identifier, :first_user);
SELECT pg_temp.reject_claim('competing verified owner', '23505 uq_identifier_claims_verified',
    :probe_identifier, :second_user, state => 'verified', verified => now());

INSERT INTO public.identifier_claims (identifier_id, user_id) VALUES (:probe_identifier, :second_user)
RETURNING id AS second_claim \gset
UPDATE public.identifier_claims SET status = 'revoked', revoked_at = now() WHERE id = :second_claim
RETURNING CASE WHEN verified_at IS NULL THEN 'PASS: a pending claim may be revoked without verification'
    ELSE 'FAIL: a pending claim may be revoked without verification' END;
UPDATE public.identifier_claims SET status = 'revoked', revoked_at = now() WHERE id = :first_claim
RETURNING CASE WHEN verified_at = now() THEN 'PASS: revocation can retain the verification time'
    ELSE 'FAIL: revocation can retain the verification time' END;

INSERT INTO public.identifier_claims (identifier_id, user_id) VALUES (:probe_identifier, :first_user)
RETURNING CASE WHEN id <> :first_claim THEN 'PASS: reopening creates a fresh claim'
    ELSE 'FAIL: reopening creates a fresh claim' END;
INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
VALUES (:probe_identifier, :second_user, 'verified', now())
RETURNING CASE WHEN id <> :second_claim THEN 'PASS: revocation releases verified ownership'
    ELSE 'FAIL: revocation releases verified ownership' END;

ROLLBACK;
