-- B1: Most recent report per identifier, breaking a timestamp tie by ID. Expected: 22 rows.
CREATE TEMP VIEW b1_latest_reports AS
WITH ranked AS (
    SELECT report.identifier_id, report.id, report.created_at,
        row_number() OVER (PARTITION BY report.identifier_id ORDER BY report.created_at DESC, report.id DESC) AS rank
    FROM public.reports AS report
)
SELECT identifier_id, id, created_at FROM ranked WHERE rank = 1;

-- B2: Each report with its predecessor in the identifier's timeline. Expected: 41 rows.
CREATE TEMP VIEW b2_report_timeline AS
SELECT report.identifier_id, report.id, report.created_at,
    lag(report.id) OVER timeline AS previous_id
FROM public.reports AS report
WINDOW timeline AS (
    PARTITION BY report.identifier_id ORDER BY report.created_at, report.id
)
ORDER BY report.identifier_id, report.created_at, report.id;

-- B3: Reports an account filed by UTC day. The cap account has one group with 10 reports.
CREATE FUNCTION pg_temp.b3_daily_counts(target_reporter_id bigint)
RETURNS TABLE (utc_date date, reports bigint)
LANGUAGE sql STABLE AS $$
    SELECT (report.created_at AT TIME ZONE 'UTC')::date, count(*)
    FROM public.reports AS report
    WHERE report.reporter_id = target_reporter_id
    GROUP BY 1
    ORDER BY 1
$$;

-- B4: Eligible reporters per represented cycle, including active cycles without reports. Expected: 38 rows.
CREATE TEMP VIEW b4_eligible_by_cycle AS
WITH cycles AS (
    SELECT identifier.id AS identifier_id, identifier.cycle FROM public.identifiers AS identifier
    UNION
    SELECT report.identifier_id, report.cycle FROM public.reports AS report
)
SELECT cycles.identifier_id, cycles.cycle, count(DISTINCT eligible.reporter_id) AS eligible_reporters
FROM cycles
LEFT JOIN LATERAL public._eligible_reports(cycles.identifier_id, cycles.cycle) AS eligible ON true
GROUP BY cycles.identifier_id, cycles.cycle;

-- B5: Claim the oldest available open report without waiting on locked rows. Expected: 1 row.
CREATE FUNCTION pg_temp.b5_claim_report(staff_id bigint)
RETURNS TABLE (report_id bigint, expires_at timestamptz)
LANGUAGE sql AS $$
    WITH available AS (
        SELECT report.id
        FROM public.reports AS report
        WHERE report.status = 'open'
            AND report.reporter_id <> staff_id
            AND (report.claim_expires_at IS NULL OR report.claim_expires_at <= statement_timestamp())
        ORDER BY report.created_at, report.id
        LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    UPDATE public.reports AS report
    SET claimed_by = staff_id,
        claimed_at = statement_timestamp(),
        claim_expires_at = statement_timestamp() + make_interval(mins => (
            SELECT setting.value FROM public.app_settings AS setting WHERE setting.key = 'moderator_claim_minutes'
        ))
    FROM available
    WHERE report.id = available.id
    RETURNING report.id, report.claim_expires_at
$$;

-- B6: Masked HIGH_RISK feed in keyset order. Expected: 3 rows with a first-page limit of 10.
CREATE FUNCTION pg_temp.b6_flags_page(cursor_time timestamptz, cursor_id bigint, page_size integer)
RETURNS TABLE (identifier_id bigint, masked_identifier text, last_flagged_at timestamptz)
LANGUAGE sql STABLE AS $$
    SELECT flag.identifier_id, flag.masked_identifier, flag.last_flagged_at
    FROM public.public_recent_flags AS flag
    WHERE (cursor_time IS NULL AND cursor_id IS NULL)
        OR (flag.last_flagged_at, flag.identifier_id) < (cursor_time, cursor_id)
    ORDER BY flag.last_flagged_at DESC, flag.identifier_id DESC
    LIMIT page_size
$$;
