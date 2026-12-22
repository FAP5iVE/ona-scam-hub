BEGIN;

SELECT CASE WHEN NOT EXISTS (
    VALUES ('high_risk_reporter_threshold', 3), ('min_reporter_age_hours', 24),
        ('max_reports_per_reporter_per_day', 10), ('anomaly_window_minutes', 10),
        ('anomaly_new_account_age_hours', 72), ('anomaly_new_reporter_threshold', 3),
        ('otp_ttl_seconds', 300), ('otp_max_attempts', 5), ('moderator_claim_minutes', 15),
        ('appeal_cooldown_days', 7)
    EXCEPT SELECT key, value FROM public.app_settings WHERE description <> ''
) THEN 'PASS: all ten policy defaults are documented'
  ELSE 'FAIL: all ten policy defaults are documented' END;

SELECT CASE WHEN NOT EXISTS (
    VALUES ('scam', 'payment_request', 'Payment request'), ('scam', 'impersonation', 'Impersonation'),
        ('scam', 'advance_fee', 'Advance fee'), ('scam', 'suspicious_link', 'Suspicious link'),
        ('scam', 'other', 'Other'), ('review', 'clear_pricing', 'Clear pricing'),
        ('review', 'reliable_delivery', 'Reliable delivery'), ('review', 'helpful_service', 'Helpful service')
    EXCEPT SELECT kind, code, label FROM public.tags WHERE active
) THEN 'PASS: five scam and three review tags are active'
  ELSE 'FAIL: five scam and three review tags are active' END;

SELECT CASE WHEN NOT EXISTS (
    VALUES ('bank', 'Example Bank'), ('telco', 'Example Telecom'),
        ('mobile_money', 'Example Mobile Money'), ('government', 'Example Public Office'),
        ('retailer', 'Example Retailer')
    EXCEPT SELECT kind, name FROM public.brands WHERE active
) THEN 'PASS: each brand kind has its synthetic institution'
  ELSE 'FAIL: each brand kind has its synthetic institution' END;

SELECT CASE WHEN count(*) = 2 THEN 'PASS: both observed prefixes cite the numbering plan'
    ELSE 'FAIL: both observed prefixes cite the numbering plan' END
FROM public.phone_prefixes
WHERE prefix IN ('88', '99') AND confidence = 'observed' AND carrier IS NULL
    AND source_note LIKE '%MACRA%2021%Table 3%';

SELECT CASE WHEN EXISTS (
    SELECT 1 FROM public.schema_migrations WHERE version = 2 AND filename = '002_settings_reference.sql'
) THEN 'PASS: migration 002 recorded itself' ELSE 'FAIL: migration 002 recorded itself' END;

WITH revised AS (
    UPDATE public.app_settings SET value = 1, updated_at = '-infinity'
    WHERE key = 'otp_max_attempts' RETURNING updated_at
)
SELECT CASE WHEN (SELECT updated_at FROM revised) = statement_timestamp()
    THEN 'PASS: policy edits take the statement timestamp'
    ELSE 'FAIL: policy edits take the statement timestamp' END;

-- A composite foreign key needs the pair even though the id alone is unique.
CREATE TABLE public.tag_link_probe (
    tag_id bigint, kind text,
    CONSTRAINT fk_tag_link_probe_tag FOREIGN KEY (tag_id, kind)
        REFERENCES public.tags (id, kind) ON DELETE RESTRICT
);
INSERT INTO public.tag_link_probe SELECT id, kind FROM public.tags;
SELECT CASE WHEN count(*) >= 8 THEN 'PASS: tag links can reference id and kind'
    ELSE 'FAIL: tag links can reference id and kind' END FROM public.tag_link_probe;

-- Reuse existing ids so rejected writes do not consume identity values.
CREATE FUNCTION pg_temp.reference_rejection(field text, candidate text) RETURNS text
LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    CASE field
        WHEN 'setting key' THEN
            UPDATE public.app_settings SET key = candidate WHERE key = 'otp_max_attempts';
        WHEN 'setting value' THEN
            UPDATE public.app_settings SET value = candidate::integer WHERE key = 'appeal_cooldown_days';
        WHEN 'tag id' THEN
            INSERT INTO public.tags (id, kind, code, label) OVERRIDING SYSTEM VALUE
            SELECT id, 'review', candidate, 'Duplicate' FROM public.tags WHERE kind = 'scam' AND code = 'other';
        WHEN 'tag link' THEN
            INSERT INTO public.tag_link_probe SELECT id, candidate
            FROM public.tags WHERE kind = 'scam' AND code = 'other';
        WHEN 'tag kind' THEN
            UPDATE public.tags SET kind = candidate WHERE kind = 'scam' AND code = 'other';
        WHEN 'tag code' THEN
            UPDATE public.tags SET code = candidate WHERE kind = 'scam' AND code = 'other';
        WHEN 'tag label' THEN
            UPDATE public.tags SET label = candidate WHERE kind = 'scam' AND code = 'other';
        WHEN 'brand id' THEN
            INSERT INTO public.brands (id, name, kind) OVERRIDING SYSTEM VALUE
            SELECT id, candidate, kind FROM public.brands WHERE name = 'Example Bank';
        WHEN 'brand kind' THEN
            UPDATE public.brands SET kind = candidate WHERE kind = 'bank';
        WHEN 'brand name' THEN
            UPDATE public.brands SET name = candidate WHERE kind = 'bank';
        WHEN 'prefix' THEN
            UPDATE public.phone_prefixes SET prefix = candidate WHERE prefix = '88';
        WHEN 'confidence' THEN
            UPDATE public.phone_prefixes SET confidence = candidate WHERE prefix = '88';
        WHEN 'carrier' THEN
            UPDATE public.phone_prefixes SET confidence = 'verified', carrier = candidate WHERE prefix = '88';
        WHEN 'source' THEN
            INSERT INTO public.phone_prefixes (prefix, confidence, carrier, source_note)
            SELECT '000000', 'verified', name, candidate FROM public.brands WHERE kind = 'telco';
    END CASE;
    RETURN 'accepted';
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN rejected_by;
END;
$$;

SELECT CASE WHEN pg_temp.reference_rejection(field, candidate) = expected
    THEN 'PASS: rejects ' ELSE 'FAIL: rejects ' END || reason
FROM (VALUES
    ('duplicate setting', 'setting key', 'otp_ttl_seconds', 'pk_app_settings_key'),
    ('zero cooldown', 'setting value', '0', 'ck_app_settings_value'),
    ('negative cooldown', 'setting value', '-1', 'ck_app_settings_value'),
    ('duplicate tag id in another kind', 'tag id', 'duplicate_probe', 'pk_tags_id'),
    ('scam tag linked as review', 'tag link', 'review', 'fk_tag_link_probe_tag'),
    ('unknown tag kind', 'tag kind', 'brand', 'ck_tags_kind'),
    ('duplicate tag in its kind', 'tag code', 'payment_request', 'uq_tags_kind_code'),
    ('empty tag code', 'tag code', '', 'ck_tags_code'),
    ('uppercase tag code', 'tag code', 'Other', 'ck_tags_code'),
    ('empty snake case segment', 'tag code', 'please__check', 'ck_tags_code'),
    ('long tag code', 'tag code', repeat('x', 49), 'ck_tags_code'),
    ('blank label', 'tag label', '', 'ck_tags_label'),
    ('untrimmed label', 'tag label', E'Other\t', 'ck_tags_label'),
    ('long label', 'tag label', repeat('x', 81), 'ck_tags_label'),
    ('duplicate brand id', 'brand id', 'Duplicate Bank', 'pk_brands_id'),
    ('unknown institution kind', 'brand kind', 'person', 'ck_brands_kind'),
    ('case variant of another brand', 'brand name', 'EXAMPLE TELECOM', 'uq_brands_lower_name'),
    ('blank brand name', 'brand name', '', 'ck_brands_name'),
    ('untrimmed brand name', 'brand name', ' Example Bank', 'ck_brands_name'),
    ('long brand name', 'brand name', repeat('x', 121), 'ck_brands_name'),
    ('duplicate prefix', 'prefix', '99', 'pk_phone_prefixes_prefix'),
    ('empty prefix', 'prefix', '', 'ck_phone_prefixes_prefix'),
    ('long prefix', 'prefix', repeat('0', 9), 'ck_phone_prefixes_prefix'),
    ('non-digit prefix', 'prefix', '0x', 'ck_phone_prefixes_prefix'),
    ('unknown confidence', 'confidence', 'likely', 'ck_phone_prefixes_confidence'),
    ('verification without carrier', 'carrier', NULL, 'ck_phone_prefixes_verified'),
    ('verification with blank carrier', 'carrier', ' ', 'ck_phone_prefixes_verified'),
    ('verification without source', 'source', NULL, 'ck_phone_prefixes_verified'),
    ('verification without date', 'source', 'Missing date', 'ck_phone_prefixes_verified')
) AS checks(reason, field, candidate, expected);

ROLLBACK;
