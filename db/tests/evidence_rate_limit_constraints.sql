BEGIN;

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000967', 'synthetic-hash') RETURNING id AS uploader \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('website', 'attachment-test.example.test', decode(repeat('ae', 32), 'hex'))
RETURNING id AS identifier \gset
INSERT INTO public.reports (reporter_id, identifier_id, cycle, channel)
VALUES (:uploader, :identifier, 1, 'website') RETURNING id AS report \gset

WITH evidence AS (
    INSERT INTO public.evidence_files (report_id, uploader_id, storage_key, mime_type, size_bytes)
    VALUES
        (:report, :uploader, '092abc01', 'application/pdf', 1),
        (:report, :uploader, '092abc02', 'image/jpeg', 2),
        (:report, :uploader, '092abc03', 'image/png', 3),
        (:report, :uploader, '092abc04', 'image/webp', 5242880)
    RETURNING mime_type, size_bytes, created_at
)
SELECT CASE WHEN count(DISTINCT mime_type) = 4 AND min(size_bytes) = 1 AND max(size_bytes) = 5242880
        AND bool_and(created_at = now())
    THEN 'PASS: evidence accepts every permitted MIME type and both size limits'
    ELSE 'FAIL: evidence accepts every permitted MIME type and both size limits' END
FROM evidence;

CREATE FUNCTION pg_temp.reject_evidence(
    original public.evidence_files, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.evidence_files', 'id')::regclass);
    original.storage_key := '092abc05';
    INSERT INTO public.evidence_files OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_evidence(evidence_files, changes, reason, expected)
FROM public.evidence_files
CROSS JOIN (VALUES
    ('unsupported evidence MIME type', '23514 ck_evidence_files_mime_type', '{"mime_type":"image/gif"}'::jsonb),
    ('zero-byte evidence', '23514 ck_evidence_files_size', '{"size_bytes":0}'),
    ('evidence above 5 MiB', '23514 ck_evidence_files_size', '{"size_bytes":5242881}'),
    ('reused evidence storage key', '23505 uq_evidence_files_storage_key', '{"storage_key":"092abc01"}'),
    ('blank evidence storage key', '23514 ck_evidence_files_storage_key', '{"storage_key":" "}'),
    ('evidence for an unknown report', '23503 fk_evidence_files_report', '{"report_id":-1}'),
    ('evidence by an unknown uploader', '23503 fk_evidence_files_uploader', '{"uploader_id":-1}')
) AS cases (reason, expected, changes)
WHERE evidence_files.storage_key = '092abc01';

INSERT INTO public.rate_limit_counters (group_key, subject_key, window_start, count)
VALUES
    ('lookup', '\xa1', '2026-01-01 00:00:00+00', 1),
    ('lookup', '\xa1', '2026-01-01 00:01:00+00', 1),
    ('lookup', '\xa2', '2026-01-01 00:00:00+00', 1),
    ('login', '\xa1', '2026-01-01 00:00:00+00', 1);

CREATE FUNCTION pg_temp.reject_counter(
    counter_group text, subject bytea, amount bigint, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.rate_limit_counters (group_key, subject_key, window_start, count)
    VALUES (counter_group, subject, '2026-01-01 00:00:00+00', amount);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_counter('lookup', '\xa1', 1, 'duplicate counter window', '23505 pk_rate_limit_counters');
SELECT pg_temp.reject_counter('lookup', '\xa3', 0, 'zero counter', '23514 ck_rate_limit_counters_count');
SELECT pg_temp.reject_counter('lookup', '\xa3', -1, 'negative counter', '23514 ck_rate_limit_counters_count');
SELECT pg_temp.reject_counter(' ', '\xa3', 1, 'blank counter group', '23514 ck_rate_limit_counters_group_key');
SELECT pg_temp.reject_counter('lookup', '\x', 1, 'empty counter subject', '23514 ck_rate_limit_counters_subject_key');

INSERT INTO public.rate_limit_counters (group_key, subject_key, window_start, count)
VALUES ('lookup', '\xa1', '2026-01-01 00:00:00+00', 1)
ON CONFLICT (group_key, subject_key, window_start)
DO UPDATE SET count = rate_limit_counters.count + EXCLUDED.count;

SELECT CASE WHEN count(*) = 4 AND bool_and(count = CASE
        WHEN group_key = 'lookup' AND subject_key = '\xa1' AND window_start = '2026-01-01 00:00:00+00' THEN 2
        ELSE 1 END)
    THEN 'PASS: upsert increments only the matching group, subject and window'
    ELSE 'FAIL: upsert increments only the matching group, subject and window' END
FROM public.rate_limit_counters;

ROLLBACK;
