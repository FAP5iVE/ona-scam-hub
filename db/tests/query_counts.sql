BEGIN;
SET LOCAL TIME ZONE 'Pacific/Auckland';
\ir ../queries/a_joins_aggregates.sql
\ir ../queries/b_windows_ctes.sql

-- Seed expectations count fixture rows or known status cases. They do not come from query output.
SELECT CASE WHEN actual = expected THEN 'PASS: ' || exercise ELSE 'FAIL: ' || exercise END
FROM (VALUES
    ('A1 reports with identifiers', (SELECT count(*) FROM a1_reports_with_identifiers), 41),
    ('A2 reports with tags', (SELECT count(*) FROM a2_reports_with_tags), 41),
    ('A3 tag kinds', (SELECT count(*) FROM a3_tag_counts), 2),
    ('A4 accounts including zeros', (SELECT count(*) FROM a4_reports_per_account), 30),
    ('A5 active cycle counts', (SELECT count(*) FROM a5_active_cycle_counts), 37),
    ('A6 brands including zeros', (SELECT count(*) FROM a6_brand_report_counts), 5),
    ('A7 verified claims', (SELECT count(*) FROM a7_verified_claims), 6),
    ('A8 pending comments by merchant', (SELECT count(*) FROM a8_pending_reviews), 6),
    ('A9 published ratings by merchant', (SELECT count(*) FROM a9_published_ratings), 6),
    ('A10 appeal dispositions', (SELECT count(*) FROM a10_appeal_counts), 3),
    ('B1 newest report per identifier', (SELECT count(*) FROM b1_latest_reports), 22),
    ('B2 report timeline entries', (SELECT count(*) FROM b2_report_timeline), 41),
    ('B4 eligible counts across cycles', (SELECT count(*) FROM b4_eligible_by_cycle), 38),
    ('B6 first masked flag page', (SELECT count(*) FROM pg_temp.b6_flags_page(NULL, NULL, 10)), 3)
) AS checks (exercise, actual, expected);

SELECT CASE WHEN (SELECT assignments FROM a3_tag_counts WHERE kind = 'scam') = 41
        AND (SELECT assignments FROM a3_tag_counts WHERE kind = 'review') = 12
        AND (SELECT sum(received) FROM a4_reports_per_account) = 41
        AND (SELECT sum(counting_reports) FROM a5_active_cycle_counts) = 34
        AND (SELECT sum(linked_reports) FROM a6_brand_report_counts) = 0
        AND (SELECT sum(pending_reviews) FROM a8_pending_reviews) = 0
        AND (SELECT sum(reviews) FROM a9_published_ratings) = 12
        AND (SELECT bool_and(reviews = 2 AND mean_rating = 4.5) FROM a9_published_ratings)
        AND (SELECT appeals FROM a10_appeal_counts WHERE status = 'accepted') = 2
        AND (SELECT appeals FROM a10_appeal_counts WHERE status = 'rejected') = 1
        AND (SELECT appeals FROM a10_appeal_counts WHERE status = 'open') = 1
        AND (SELECT sum(eligible_reporters) FROM b4_eligible_by_cycle) = 32
    THEN 'PASS: seed counts distinguish status, eligibility and tag kinds'
    ELSE 'FAIL: seed counts distinguish status, eligibility and tag kinds' END;

WITH tied AS (
    SELECT report.id, report.identifier_id
    FROM public.reports AS report
    JOIN public.identifiers AS identifier ON identifier.id = report.identifier_id
    WHERE identifier.normalized_value = '+265000000207'
    ORDER BY report.id
), order_ids AS (
    SELECT array_agg(id ORDER BY id) AS ids, min(identifier_id) AS identifier_id FROM tied
)
SELECT CASE WHEN cardinality(ids) = 3
        AND (SELECT id FROM b1_latest_reports WHERE identifier_id = order_ids.identifier_id) = ids[3]
        AND (SELECT previous_id FROM b2_report_timeline WHERE id = ids[1]) IS NULL
        AND (SELECT previous_id FROM b2_report_timeline WHERE id = ids[2]) = ids[1]
        AND (SELECT previous_id FROM b2_report_timeline WHERE id = ids[3]) = ids[2]
    THEN 'PASS: B1 and B2 break a three-report timestamp tie by ID'
    ELSE 'FAIL: B1 and B2 break a three-report timestamp tie by ID' END
FROM order_ids;

SELECT CASE WHEN count(*) = 1 AND bool_and(latest.id = timeline.id AND timeline.previous_id IS NULL)
    THEN 'PASS: B1 and B2 handle a one-report identifier'
    ELSE 'FAIL: B1 and B2 handle a one-report identifier' END
FROM public.identifiers AS identifier
JOIN b1_latest_reports AS latest ON latest.identifier_id = identifier.id
JOIN b2_report_timeline AS timeline ON timeline.identifier_id = identifier.id
WHERE identifier.normalized_value = '+265000000202';

SELECT CASE WHEN count(*) = 1 AND min(daily.reports) = 10
    THEN 'PASS: B3 counts ten same-UTC-day submissions'
    ELSE 'FAIL: B3 counts ten same-UTC-day submissions' END
FROM public.users AS reporter
CROSS JOIN LATERAL pg_temp.b3_daily_counts(reporter.id) AS daily
WHERE reporter.phone_normalized = '+265000000111';

SELECT id AS moderator_id FROM public.users WHERE phone_normalized = '+265000000127' \gset
SELECT report_id, expires_at FROM pg_temp.b5_claim_report(:moderator_id) \gset
SELECT CASE WHEN count(*) = 1 AND bool_and(claimed_by = :moderator_id
        AND claim_expires_at = :'expires_at'::timestamptz
        AND claim_expires_at - claimed_at = interval '15 minutes')
    THEN 'PASS: B5 claims one report with the configured expiry'
    ELSE 'FAIL: B5 claims one report with the configured expiry' END
FROM public.reports WHERE id = :report_id;

WITH first_flag AS (
    SELECT * FROM pg_temp.b6_flags_page(NULL, NULL, 1)
), remainder AS (
    SELECT page.*
    FROM first_flag
    CROSS JOIN LATERAL pg_temp.b6_flags_page(first_flag.last_flagged_at, first_flag.identifier_id, 10) AS page
), combined AS (
    SELECT * FROM first_flag UNION ALL SELECT * FROM remainder
)
SELECT CASE WHEN count(*) = 3 AND count(DISTINCT identifier_id) = 3
        AND array_agg(masked_identifier ORDER BY masked_identifier)
            = ARRAY['+265 ******04', '+265 ******05', '+265 ******12']::text[]
    THEN 'PASS: B6 cursor resumes without duplicates and returns masks only'
    ELSE 'FAIL: B6 cursor resumes without duplicates and returns masks only' END
FROM combined;

ROLLBACK;
