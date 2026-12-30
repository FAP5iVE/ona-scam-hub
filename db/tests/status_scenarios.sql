BEGIN;
SET LOCAL TIME ZONE 'Pacific/Auckland';

CREATE FUNCTION pg_temp.reporter(suffix integer, account_age interval)
RETURNS bigint LANGUAGE sql AS $$
    INSERT INTO public.users (phone_normalized, password_hash, created_at, phone_verified_at)
    VALUES ('+265000000' || suffix::text, 'synthetic-hash', now() - account_age, now() - account_age)
    RETURNING id;
$$;

CREATE FUNCTION pg_temp.expect_status(
    target_identifier bigint, expected_status text, expected_count integer, expected_hold boolean, scenario text
) RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    PERFORM public.recompute_identifier_status(target_identifier);
    IF EXISTS (
        SELECT 1 FROM public.identifiers
        WHERE id = target_identifier AND status = expected_status
            AND report_count = expected_count AND anomaly_hold = expected_hold
    ) AND public.independent_reporter_count(target_identifier) = expected_count
        AND public.anomaly_hold_applies(target_identifier) = expected_hold THEN
        RETURN 'PASS: ' || scenario;
    END IF;
    RETURN 'FAIL: ' || scenario;
END;
$$;

SELECT pg_temp.reporter(950, interval '7 days') AS first_reporter,
    pg_temp.reporter(951, interval '7 days') AS second_reporter,
    pg_temp.reporter(952, interval '7 days') AS third_reporter,
    pg_temp.reporter(953, interval '7 days') AS fourth_reporter,
    pg_temp.reporter(954, interval '7 days') AS owner,
    pg_temp.reporter(955, interval '36 hours') AS young_reporter,
    pg_temp.reporter(956, interval '48 hours') AS burst_first,
    pg_temp.reporter(957, interval '48 hours') AS burst_second,
    pg_temp.reporter(958, interval '48 hours') AS burst_third \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000959', 'synthetic-hash', 'moderator') RETURNING id AS moderator \gset

INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('phone', '+265000000954', decode(repeat('95', 32), 'hex')) RETURNING id AS target \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('phone', '+265000000960', decode(repeat('96', 32), 'hex')) RETURNING id AS burst_target \gset

SELECT pg_temp.expect_status(:target, 'UNKNOWN', 0, false, 'no active report is unknown');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:target, :first_reporter, 1, 'call') RETURNING id AS first_report \gset
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 1, false, 'one independent reporter is pending');

CREATE FUNCTION pg_temp.expect_duplicate(duplicate_id bigint)
RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
    SELECT identifier_id, reporter_id, cycle, channel, created_at - interval '1 day'
    FROM public.reports WHERE id = duplicate_id;
    RETURN 'FAIL: a counting report from the same reporter was accepted across days';
EXCEPTION WHEN unique_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN rejected_by = 'uq_reports_counting'
        THEN 'PASS: a second counting report is refused even on a different day'
        ELSE 'FAIL: duplicate rejected by ' || rejected_by END;
END;
$$;

SELECT pg_temp.expect_duplicate(:first_report);

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:target, :first_reporter, 2, 'call') RETURNING id AS other_cycle_report \gset
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 1, false, 'a report in another cycle does not count twice');
DELETE FROM public.reports WHERE id = :other_cycle_report;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:target, :second_reporter, 1, 'sms');
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 2, false, 'two independent reporters are pending');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:target, :third_reporter, 1, 'social') RETURNING id AS third_report \gset
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 3, false, 'the third independent reporter makes high risk');

SELECT status_changed_at AS entered_high_risk, last_flagged_at AS flagged
FROM public.identifiers WHERE id = :target \gset
SELECT CASE WHEN :'entered_high_risk'::timestamptz = :'flagged'::timestamptz
    THEN 'PASS: entering high risk records the transition and flag time'
    ELSE 'FAIL: entering high risk records the transition and flag time' END;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:target, :fourth_reporter, 1, 'website') RETURNING id AS fourth_report \gset
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 4, false, 'four independent reporters stay high risk');
SELECT CASE WHEN status_changed_at = :'entered_high_risk'::timestamptz AND last_flagged_at = :'flagged'::timestamptz
    THEN 'PASS: count-only changes preserve both transition timestamps'
    ELSE 'FAIL: count-only changes preserve both transition timestamps' END
FROM public.identifiers WHERE id = :target;

UPDATE public.app_settings SET value = 5 WHERE key = 'high_risk_reporter_threshold';
SELECT CASE WHEN derived.status = 'PENDING_REVIEW' AND identifier.status = 'HIGH_RISK'
    THEN 'PASS: read-only derivation detects drift after the threshold changes'
    ELSE 'FAIL: read-only derivation detects drift after the threshold changes' END
FROM public.identifiers AS identifier
CROSS JOIN LATERAL public.derive_identifier_status(identifier.id, statement_timestamp()) AS derived
WHERE identifier.id = :target;
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 4, false, 'changing the configured threshold changes status');
SELECT CASE WHEN last_flagged_at = :'flagged'::timestamptz AND status_changed_at > :'entered_high_risk'::timestamptz
    THEN 'PASS: leaving high risk retains the old flag time internally'
    ELSE 'FAIL: leaving high risk retains the old flag time internally' END
FROM public.identifiers WHERE id = :target;

UPDATE public.app_settings SET value = 3 WHERE key = 'high_risk_reporter_threshold';
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 4, false, 'restoring the threshold restores high risk');
UPDATE public.reports SET status = 'retracted' WHERE id = :fourth_report;
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 3, false, 'a retracted report stops counting');
UPDATE public.reports
SET status = 'rejected', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic rejection'
WHERE id = :third_report;
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 2, false, 'rejecting the decisive third report drops high risk');

INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
VALUES (:target, :owner, 'verified', now()) RETURNING id AS verified_claim \gset
-- Model a report that predates verification of the reporter's ownership. BC-07 rejects new owner reports at intake.
INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
VALUES (:target, :owner, 1, 'call', now() - interval '1 day');
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 2, false, 'a current verified owner does not count');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
VALUES (:target, :young_reporter, 1, 'sms', now() - interval '18 hours');
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 2, false, 'age at submission excludes the under-age reporter');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
SELECT :burst_target, reporter_id, 1, 'sms', now() - interval '2 minutes'
FROM (VALUES (:burst_first), (:burst_second), (:burst_third)) AS burst (reporter_id);
SELECT pg_temp.expect_status(:burst_target, 'PENDING_REVIEW', 3, true, 'a burst from new eligible accounts stays pending');
UPDATE public.reports SET created_at = now() - interval '11 minutes' WHERE identifier_id = :burst_target;
SELECT pg_temp.expect_status(:burst_target, 'HIGH_RISK', 3, false, 'a hold expires when the reports leave the window');

UPDATE public.identifiers SET locked_by = :moderator, locked_at = now() WHERE id = :target;
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 2, false, 'a staff lock overrides ordinary counts');

INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
VALUES (:target, :verified_claim, :owner, 'HIGH_RISK', 'Synthetic appeal') RETURNING id AS first_appeal \gset
SELECT pg_temp.expect_status(:target, 'UNDER_APPEAL', 2, false, 'an open appeal overrides a staff lock');
UPDATE public.appeals
SET status = 'rejected', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic rejection'
WHERE id = :first_appeal;
SELECT pg_temp.expect_status(:target, 'HIGH_RISK', 2, false, 'a rejected appeal restores the state derived from the lock');

INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
VALUES (:target, :verified_claim, :owner, 'HIGH_RISK', 'Synthetic follow-up appeal') RETURNING id AS accepted_appeal \gset
-- Represent BC-12's accepted-appeal writes before recalculation. The service owns proof, cooldown and moderation.
UPDATE public.appeals
SET status = 'accepted', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic approval'
WHERE id = :accepted_appeal;
UPDATE public.reports SET status = 'superseded'
WHERE identifier_id = :target AND cycle = 1 AND status IN ('open', 'accepted');
UPDATE public.identifiers SET status = 'DELISTED', locked_by = NULL, locked_at = NULL, status_changed_at = clock_timestamp()
WHERE id = :target;
SELECT pg_temp.expect_status(:target, 'DELISTED', 0, false, 'an accepted appeal leaves the identifier delisted');
SELECT CASE WHEN cycle = 1 THEN 'PASS: delisting retains the closed cycle until a new report'
    ELSE 'FAIL: delisting retains the closed cycle until a new report' END
FROM public.identifiers WHERE id = :target;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel) VALUES (:target, :owner, 2, 'call');
SELECT pg_temp.expect_status(:target, 'DELISTED', 0, false, 'an ineligible owner report cannot reopen a closed cycle');

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel) VALUES (:target, :first_reporter, 2, 'call');
SELECT pg_temp.expect_status(:target, 'PENDING_REVIEW', 1, false, 'a fresh report reopens a new cycle after delisting');
SELECT CASE WHEN cycle = 2 THEN 'PASS: a fresh report advances the cycle'
    ELSE 'FAIL: a fresh report advances the cycle' END
FROM public.identifiers WHERE id = :target;

UPDATE public.users SET is_active = false WHERE id = :first_reporter;
SELECT pg_temp.expect_status(:target, 'UNKNOWN', 0, false, 'a currently inactive reporter stops counting');
UPDATE public.users SET is_active = true, phone_verified_at = NULL WHERE id = :first_reporter;
SELECT pg_temp.expect_status(:target, 'UNKNOWN', 0, false, 'a currently unverified reporter stops counting');

-- Give BC-07 a UTC boundary fixture for the recorded cap. Submission enforcement belongs under the reporter lock.
WITH utc_day AS (
    SELECT date_trunc('day', now(), 'UTC') AS starts
), targets AS (
    INSERT INTO public.identifiers (type, normalized_value, lookup_key)
    SELECT 'website', 'daily-cap-' || sequence || '.example.test',
        decode(lpad(to_hex(4096 + sequence), 64, '0'), 'hex')
    FROM generate_series(1, 11) AS sequence
    RETURNING id
), numbered_targets AS (
    SELECT id, row_number() OVER (ORDER BY id) AS position FROM targets
), filed AS (
    INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, created_at)
    SELECT id, :second_reporter, 1, 'website', starts - CASE WHEN position = 1 THEN interval '1 second' ELSE interval '0 seconds' END
    FROM numbered_targets CROSS JOIN utc_day
    RETURNING created_at
)
SELECT CASE WHEN count(*) FILTER (WHERE created_at >= starts) = value AND count(*) = value + 1
    THEN 'PASS: the UTC-day fixture reaches the daily setting without counting yesterday'
    ELSE 'FAIL: the UTC-day fixture reaches the daily setting without counting yesterday' END
FROM filed CROSS JOIN utc_day CROSS JOIN public.app_settings
WHERE key = 'max_reports_per_reporter_per_day'
GROUP BY value;

SELECT CASE WHEN public.mask_identifier(kind, canonical) = expected
    THEN 'PASS: masks ' || scenario ELSE 'FAIL: masks ' || scenario END
FROM (VALUES
    ('phone', '+265000000923', '+265 ******23', 'a phone'),
    ('email', 'synthetic+tag@example.test', '***@example.test', 'an email'),
    ('social', 'instagram:synthetic.handle', 'instagram:***', 'a social handle'),
    ('website', 'synthetic.example.test', '***', 'a website'),
    ('phone', 'synthetic.example.test', '***', 'a malformed phone'),
    ('email', 'malformed@example.test@private', '***', 'a malformed email'),
    ('social', 'private:synthetic.handle', '***', 'a malformed platform')
) AS cases (kind, canonical, expected, scenario);

CREATE FUNCTION pg_temp.expect_missing_setting(target_identifier bigint)
RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM public.app_settings WHERE key = 'min_reporter_age_hours';
    PERFORM public.recompute_identifier_status(target_identifier);
    RETURN 'FAIL: recompute accepted a missing policy setting';
EXCEPTION WHEN raise_exception THEN
    IF SQLERRM <> 'Missing status setting: min_reporter_age_hours' THEN
        RAISE;
    END IF;
    RETURN 'PASS: recompute rejects a missing policy setting';
END;
$$;

SELECT pg_temp.expect_missing_setting(:target);

ROLLBACK;
