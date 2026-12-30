BEGIN;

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
