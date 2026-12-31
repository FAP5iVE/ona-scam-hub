BEGIN;

-- D5 retains the tested defaults and does not overwrite an explicitly changed value.
UPDATE public.app_settings AS setting SET description = policy.description
FROM (VALUES
    ('anomaly_window_minutes', 10, 'Rolling submission window in minutes; includes bursts within five minutes'),
    ('anomaly_new_account_age_hours', 72, 'Account age in hours at submission below which an eligible reporter is new'),
    ('anomaly_new_reporter_threshold', 3, 'Distinct new eligible reporters in the window needed for an anomaly hold')
) AS policy(key, default_value, description)
WHERE setting.key = policy.key AND setting.value = policy.default_value
    AND setting.description IS DISTINCT FROM policy.description;

-- One non-routable example for a live smoke check. No demo login or privileged account is created.
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES (
    'website',
    'hosted-smoke.example.test',
    public.hmac(
        convert_to('website:hosted-smoke.example.test', 'UTF8'),
        convert_to(:'identifier_hmac_key', 'UTF8'),
        'sha256'
    )
)
ON CONFLICT (lookup_key) DO NOTHING;

COMMIT;
