BEGIN;

SELECT CASE WHEN to_regprocedure('public.hmac(bytea,bytea,text)') IS NOT NULL
    THEN 'PASS: pgcrypto provides bytea HMAC'
    ELSE 'FAIL: pgcrypto provides bytea HMAC' END;

SELECT CASE WHEN public.similarity('ledger', 'ledger') = 1
    THEN 'PASS: pg_trgm compares matching text'
    ELSE 'FAIL: pg_trgm compares matching text' END;

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM public.schema_migrations
    WHERE version = 1 AND filename = '001_extensions_and_helpers.sql'
        AND sha256 COLLATE "C" ~ '^[0-9a-f]{64}$' AND applied_at IS NOT NULL
) THEN 'PASS: migration 001 recorded itself'
  ELSE 'FAIL: migration 001 recorded itself' END;

CREATE TEMP TABLE timestamp_probe (updated_at timestamptz);
CREATE TRIGGER stamp_probe BEFORE UPDATE ON timestamp_probe
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO timestamp_probe VALUES (NULL), (NULL);
WITH changed AS (
    UPDATE timestamp_probe SET updated_at = '-infinity' RETURNING updated_at
)
SELECT CASE WHEN count(*) = 2 AND count(*) FILTER (WHERE updated_at = statement_timestamp()) = 2
    THEN 'PASS: both rows receive the update statement time'
    ELSE 'FAIL: both rows receive the update statement time' END
FROM changed;

WITH recorded AS (
    INSERT INTO public.schema_migrations (version, filename, sha256)
    VALUES (998, '998_probe.sql', repeat('a', 64)) RETURNING applied_at
)
SELECT CASE WHEN (SELECT applied_at FROM recorded) = now()
    THEN 'PASS: the ledger defaults to transaction time'
    ELSE 'FAIL: the ledger defaults to transaction time' END;

-- A different constraint rejecting the same row must not hide a missing one.
CREATE FUNCTION pg_temp.ledger_rejection(
    candidate_version integer, candidate_filename text, candidate_hash text, candidate_time timestamptz
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
BEGIN
    INSERT INTO public.schema_migrations (version, filename, sha256, applied_at)
    VALUES (candidate_version, candidate_filename, candidate_hash, candidate_time);
    RETURN 'accepted';
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    RETURN CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
END;
$$;

SELECT CASE WHEN pg_temp.ledger_rejection(version, filename, sha256, applied_at) = expected
    THEN 'PASS: ledger rejects ' ELSE 'FAIL: ledger rejects ' END || reason
FROM (VALUES
    ('duplicate version', 998, '999_probe.sql', repeat('a', 64), now(), 'pk_schema_migrations_version'),
    ('duplicate filename', 999, '998_probe.sql', repeat('a', 64), now(), 'uq_schema_migrations_filename'),
    ('zero version', 0, '000_probe.sql', repeat('a', 64), now(), 'ck_schema_migrations_version'),
    ('negative version', -1, '999_probe.sql', repeat('a', 64), now(), 'ck_schema_migrations_version'),
    ('short hash', 999, '999_probe.sql', repeat('a', 63), now(), 'ck_schema_migrations_sha256'),
    ('long hash', 999, '999_probe.sql', repeat('a', 65), now(), 'ck_schema_migrations_sha256'),
    ('uppercase hash', 999, '999_probe.sql', repeat('F', 64), now(), 'ck_schema_migrations_sha256'),
    ('non-hex hash', 999, '999_probe.sql', repeat('g', 64), now(), 'ck_schema_migrations_sha256'),
    ('null version', NULL, '999_probe.sql', repeat('a', 64), now(), 'version'),
    ('null filename', 999, NULL, repeat('a', 64), now(), 'filename'),
    ('null hash', 999, '999_probe.sql', NULL, now(), 'sha256'),
    ('null timestamp', 999, '999_probe.sql', repeat('a', 64), NULL, 'applied_at')
) AS cases(reason, version, filename, sha256, applied_at, expected);

ROLLBACK;
