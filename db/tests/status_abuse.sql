BEGIN;
SET LOCAL TIME ZONE 'UTC';

INSERT INTO public.users (phone_normalized, password_hash, created_at, phone_verified_at)
SELECT '+265000000' || suffix, 'synthetic-hash', joined_at, joined_at
FROM (VALUES
    (940, now() - interval '48 hours'),
    (941, now() - interval '49 hours'),
    (942, now() - interval '50 hours'),
    (943, now() - interval '1 hour'),
    (944, now() - interval '1 hour'),
    (945, now() - interval '1 hour'),
    (946, now() - interval '4 days'),
    (947, now() - interval '4 days'),
    (948, now() - interval '4 days')
) AS account(suffix, joined_at);

CREATE TEMP VIEW abuse_reporters AS
SELECT right(phone_normalized, 3)::integer AS suffix, id
FROM public.users WHERE phone_normalized BETWEEN '+265000000940' AND '+265000000948';

INSERT INTO public.identifiers (type, normalized_value, lookup_key)
SELECT 'website', host, public.digest(host, 'sha256')
FROM (VALUES ('status-burst.example.test'), ('status-cohort-new.example.test'),
    ('status-cohort-aged.example.test'), ('status-repeat.example.test')) AS identifier(host);

CREATE TEMP VIEW abuse_targets AS
SELECT id, normalized_value AS host FROM public.identifiers
WHERE type = 'website' AND normalized_value IN ('status-burst.example.test',
    'status-cohort-new.example.test', 'status-cohort-aged.example.test', 'status-repeat.example.test');

CREATE FUNCTION pg_temp.expect_abuse_status(
    target_host text, expected_status text, expected_count integer, expected_hold boolean,
    scenario text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    target_id bigint;
BEGIN
    SELECT id INTO STRICT target_id FROM abuse_targets WHERE host = target_host;
    PERFORM public.recompute_identifier_status(target_id);
    RETURN CASE WHEN EXISTS (
        SELECT 1 FROM public.identifiers WHERE id = target_id AND status = expected_status
            AND report_count = expected_count AND anomaly_hold = expected_hold
    ) THEN 'PASS: ' ELSE 'FAIL: ' END || scenario;
END;
$$;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
SELECT target.id, reporter.id, 1, 'sms', now() - (942 - reporter.suffix) * interval '2 minutes'
FROM abuse_targets AS target CROSS JOIN abuse_reporters AS reporter
WHERE target.host = 'status-burst.example.test' AND reporter.suffix BETWEEN 940 AND 942;
SELECT pg_temp.expect_abuse_status('status-burst.example.test', 'PENDING_REVIEW', 3, true,
    'three eligible new reporters filing within five minutes are held');

UPDATE public.app_settings SET value = 4 WHERE key = 'anomaly_new_reporter_threshold';
SELECT pg_temp.expect_abuse_status('status-burst.example.test', 'HIGH_RISK', 3, false,
    'raising the configured anomaly threshold releases the hold');
UPDATE public.app_settings SET value = 3 WHERE key = 'anomaly_new_reporter_threshold';
SELECT pg_temp.expect_abuse_status('status-burst.example.test', 'PENDING_REVIEW', 3, true,
    'restoring the configured anomaly threshold reinstates the hold');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
SELECT target.id, reporter.id, 1, 'sms', now()
FROM abuse_targets AS target CROSS JOIN abuse_reporters AS reporter
WHERE target.host = 'status-cohort-new.example.test' AND reporter.suffix BETWEEN 943 AND 945;
SELECT pg_temp.expect_abuse_status('status-cohort-new.example.test', 'UNKNOWN', 0, false,
    'three accounts created together below minimum age cannot count');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
SELECT target.id, reporter.id, 1, 'sms', now()
FROM abuse_targets AS target CROSS JOIN abuse_reporters AS reporter
WHERE target.host = 'status-cohort-aged.example.test' AND reporter.suffix BETWEEN 946 AND 948;
SELECT pg_temp.expect_abuse_status('status-cohort-aged.example.test', 'HIGH_RISK', 3, false,
    'creation time alone does not disqualify eligible accounts older than the anomaly age');

UPDATE public.app_settings SET value = 120 WHERE key = 'anomaly_new_account_age_hours';
SELECT pg_temp.expect_abuse_status('status-cohort-aged.example.test', 'PENDING_REVIEW', 3, true,
    'raising the configured new-account age changes the aged cohort outcome');
UPDATE public.app_settings SET value = 72 WHERE key = 'anomaly_new_account_age_hours';

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
SELECT target.id, reporter.id, 1, 'sms', date_trunc('day', now(), 'UTC') - interval '1 second'
FROM abuse_targets AS target CROSS JOIN abuse_reporters AS reporter
WHERE target.host = 'status-repeat.example.test' AND reporter.suffix = 946;

CREATE FUNCTION pg_temp.duplicate_on_next_day() RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    violated_constraint text;
BEGIN
    INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
    SELECT target.id, reporter.id, 1, 'sms', date_trunc('day', now(), 'UTC')
    FROM abuse_targets AS target CROSS JOIN abuse_reporters AS reporter
    WHERE target.host = 'status-repeat.example.test' AND reporter.suffix = 946;
    RETURN 'FAIL: repeat reporter filed a second counting report on a later UTC day';
EXCEPTION WHEN unique_violation THEN
    GET STACKED DIAGNOSTICS violated_constraint = CONSTRAINT_NAME;
    RETURN CASE WHEN violated_constraint = 'uq_reports_counting'
        THEN 'PASS: one reporter cannot split counting reports across UTC days'
        ELSE 'FAIL: repeat reporter blocked by the wrong constraint' END;
END;
$$;

SELECT pg_temp.duplicate_on_next_day();
SELECT pg_temp.expect_abuse_status('status-repeat.example.test', 'PENDING_REVIEW', 1, false,
    'one reporter still contributes only one independent count across UTC days');

ROLLBACK;
