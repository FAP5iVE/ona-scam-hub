CREATE FUNCTION public._status_setting(setting_key text)
RETURNS integer
LANGUAGE plpgsql STABLE STRICT
AS $$
DECLARE
    setting_value integer;
BEGIN
    SELECT value INTO setting_value FROM public.app_settings WHERE key = setting_key;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Missing status setting: %', setting_key;
    END IF;
    RETURN setting_value;
END;
$$;

CREATE FUNCTION public._eligible_reports(target_identifier_id bigint, target_cycle integer)
RETURNS TABLE (report_id bigint, reporter_id bigint, submitted_at timestamptz, account_created_at timestamptz)
LANGUAGE plpgsql STABLE STRICT
AS $$
DECLARE
    minimum_age interval := make_interval(hours => public._status_setting('min_reporter_age_hours'));
BEGIN
    RETURN QUERY
    SELECT report.id, report.reporter_id, report.created_at, reporter.created_at
    FROM public.reports AS report
    JOIN public.users AS reporter ON reporter.id = report.reporter_id
    WHERE report.identifier_id = target_identifier_id
        AND report.cycle = target_cycle
        AND report.status IN ('open', 'accepted')
        AND reporter.is_active
        AND reporter.deleted_at IS NULL
        AND reporter.phone_verified_at IS NOT NULL
        AND report.created_at - reporter.created_at >= minimum_age
        AND NOT EXISTS (
            SELECT 1
            FROM public.identifier_claims AS claim
            WHERE claim.identifier_id = target_identifier_id AND claim.user_id = reporter.id AND claim.status = 'verified'
        );
END;
$$;

CREATE FUNCTION public._status_report_metrics(
    target_identifier_id bigint, target_cycle integer, evaluated_at timestamptz
)
RETURNS TABLE (report_count integer, anomaly_hold boolean)
LANGUAGE plpgsql STABLE STRICT
AS $$
DECLARE
    new_account_age interval := make_interval(hours => public._status_setting('anomaly_new_account_age_hours'));
    window_start timestamptz := evaluated_at - make_interval(mins => public._status_setting('anomaly_window_minutes'));
    hold_threshold integer := public._status_setting('anomaly_new_reporter_threshold');
BEGIN
    RETURN QUERY
    SELECT count(DISTINCT report.reporter_id)::integer,
        count(DISTINCT report.reporter_id) FILTER (
            WHERE report.submitted_at BETWEEN window_start AND evaluated_at
                AND report.submitted_at - report.account_created_at < new_account_age
        ) >= hold_threshold
    FROM public._eligible_reports(target_identifier_id, target_cycle) AS report;
END;
$$;

CREATE FUNCTION public.independent_reporter_count(identifier_id bigint)
RETURNS integer
LANGUAGE sql STABLE STRICT
AS $$
    SELECT COALESCE((
        SELECT metrics.report_count
        FROM public.identifiers AS identifier
        CROSS JOIN LATERAL public._status_report_metrics(identifier.id, identifier.cycle, statement_timestamp()) AS metrics
        WHERE identifier.id = $1
    ), 0);
$$;

CREATE FUNCTION public.anomaly_hold_applies(identifier_id bigint)
RETURNS boolean
LANGUAGE sql STABLE STRICT
AS $$
    SELECT COALESCE((
        SELECT metrics.anomaly_hold
        FROM public.identifiers AS identifier
        CROSS JOIN LATERAL public._status_report_metrics(identifier.id, identifier.cycle, statement_timestamp()) AS metrics
        WHERE identifier.id = $1
    ), false);
$$;

CREATE FUNCTION public.derive_identifier_status(target_identifier_id bigint, evaluated_at timestamptz)
RETURNS TABLE (status text, cycle integer, report_count integer, anomaly_hold boolean)
LANGUAGE plpgsql STABLE STRICT
AS $$
DECLARE
    stored_status text;
    stored_cycle integer;
    has_staff_lock boolean;
    has_open_appeal boolean;
    active_cycle integer;
    high_risk_threshold integer := public._status_setting('high_risk_reporter_threshold');
BEGIN
    SELECT identifier.status, identifier.cycle, identifier.locked_by IS NOT NULL
        INTO STRICT stored_status, stored_cycle, has_staff_lock
    FROM public.identifiers AS identifier
    WHERE identifier.id = target_identifier_id;

    SELECT EXISTS (
        SELECT 1 FROM public.appeals AS appeal
        WHERE appeal.identifier_id = target_identifier_id AND appeal.status = 'open'
    ) INTO has_open_appeal;

    active_cycle := stored_cycle;
    -- The report service places the first admissible post-delisting report in the next cycle under the same lock.
    IF stored_status = 'DELISTED' AND NOT has_open_appeal AND EXISTS (
        SELECT 1 FROM public._eligible_reports(target_identifier_id, stored_cycle + 1)
    ) THEN
        active_cycle := stored_cycle + 1;
    END IF;

    RETURN QUERY
    SELECT CASE
            WHEN has_open_appeal THEN 'UNDER_APPEAL'
            WHEN stored_status = 'DELISTED' AND active_cycle = stored_cycle THEN 'DELISTED'
            WHEN has_staff_lock THEN 'HIGH_RISK'
            WHEN metrics.report_count = 0 THEN 'UNKNOWN'
            WHEN metrics.anomaly_hold OR metrics.report_count < high_risk_threshold THEN 'PENDING_REVIEW'
            ELSE 'HIGH_RISK'
        END,
        active_cycle, metrics.report_count, metrics.anomaly_hold
    FROM public._status_report_metrics(target_identifier_id, active_cycle, evaluated_at) AS metrics;
END;
$$;

CREATE FUNCTION public.recompute_identifier_status(identifier_id bigint)
RETURNS text
LANGUAGE plpgsql STRICT
AS $$
DECLARE
    previous_status text;
    evaluated_at timestamptz;
    derived record;
BEGIN
    SELECT identifier.status INTO STRICT previous_status
    FROM public.identifiers AS identifier
    WHERE identifier.id = $1
    FOR UPDATE;

    evaluated_at := clock_timestamp();
    SELECT * INTO STRICT derived FROM public.derive_identifier_status($1, evaluated_at);

    UPDATE public.identifiers AS identifier
    SET status = derived.status,
        cycle = derived.cycle,
        report_count = derived.report_count,
        anomaly_hold = derived.anomaly_hold,
        status_changed_at = CASE WHEN derived.status <> previous_status THEN evaluated_at ELSE identifier.status_changed_at END,
        last_flagged_at = CASE WHEN derived.status = 'HIGH_RISK' AND previous_status <> 'HIGH_RISK'
            THEN evaluated_at ELSE identifier.last_flagged_at END
    WHERE identifier.id = $1 AND (
        identifier.status, identifier.cycle, identifier.report_count, identifier.anomaly_hold
    ) IS DISTINCT FROM (
        derived.status, derived.cycle, derived.report_count, derived.anomaly_hold
    );

    RETURN derived.status;
END;
$$;

CREATE FUNCTION public.mask_identifier(type text, normalized_value text)
RETURNS text
LANGUAGE sql IMMUTABLE STRICT
AS $$
    SELECT CASE
        WHEN $1 = 'phone' AND $2 COLLATE "C" ~ '^\+265[0-9]{9}$' THEN '+265 ******' || right($2, 2)
        WHEN $1 = 'email' AND $2 COLLATE "C" ~ '^[^@[:space:]]+@[a-z0-9-]+(\.[a-z0-9-]+)+$'
            THEN '***@' || split_part($2, '@', 2)
        WHEN $1 = 'social' AND $2 COLLATE "C" ~ '^(facebook|instagram|tiktok|whatsapp|x):[a-z0-9_.]+$'
            THEN split_part($2, ':', 1) || ':***'
        ELSE '***'
    END;
$$;

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
