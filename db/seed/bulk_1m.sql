BEGIN;

DO $$
BEGIN
    IF EXISTS (SELECT FROM public.identifiers) THEN
        RAISE EXCEPTION 'Rebuild a fresh disposable database before loading the scale seed.';
    END IF;
END;
$$;

INSERT INTO public.users (phone_normalized, password_hash, role, phone_verified_at, created_at)
SELECT '+265000000' || number, 'synthetic-scale-disabled', CASE WHEN number >= 601 THEN 'merchant' ELSE 'reporter' END,
    '2026-01-01 00:00:00+00', '2025-01-01 00:00:00+00'
FROM (SELECT generate_series(301, 420) AS number UNION ALL SELECT generate_series(601, 660)) AS scale_user;

WITH generated AS (
    SELECT number, CASE number
        WHEN 1 THEN 'onapay.example.test'
        WHEN 2 THEN 'onapayy.example.test'
        WHEN 3 THEN 'ona-pay.example.test'
        WHEN 4 THEN 'onapay-help.example.test'
        ELSE 'bulk-' || number || '.scale.example.test' END AS domain
    FROM generate_series(1, 1000000) AS series(number)
)
INSERT INTO public.identifiers (type, normalized_value, lookup_key, status, report_count, last_flagged_at)
SELECT 'website', domain, public.hmac(convert_to('website:' || domain, 'UTF8'), convert_to(:'identifier_hmac_key', 'UTF8'),
    'sha256'),
    CASE WHEN number % 10000 = 0 THEN 'HIGH_RISK'
         WHEN number % 50 = 10 THEN 'PENDING_REVIEW'
         ELSE 'UNKNOWN' END,
    CASE WHEN number % 10000 = 0 THEN 3 WHEN number % 50 = 10 THEN 1 ELSE 0 END,
    CASE WHEN number % 10000 = 0 THEN timestamptz '2026-01-02 00:00:00+00' + number * interval '1 second' END
FROM generated;

INSERT INTO public.reports (reporter_id, identifier_id, cycle, channel, status, created_at)
SELECT reporter.id, identifier.id, 1, 'website',
    CASE WHEN number % 10000 = 0 OR number % 50 = 10 THEN 'open' ELSE 'retracted' END,
    timestamptz '2026-01-02 00:00:00+00' + number * interval '1 second'
FROM generate_series(10, 1000000, 10) AS series(number)
JOIN public.identifiers AS identifier ON identifier.normalized_value = 'bulk-' || number || '.scale.example.test'
CROSS JOIN LATERAL generate_series(1, CASE WHEN number % 10000 = 0 THEN 3 ELSE 1 END) AS proof(slot)
JOIN public.users AS reporter ON reporter.phone_normalized = '+265000000' || (301 + (number / 10 + slot) % 120);

INSERT INTO public.report_tags (report_id, tag_id)
SELECT report.id, tag.id
FROM public.reports AS report
CROSS JOIN public.tags AS tag
WHERE tag.kind = 'scam' AND tag.code = 'payment_request';

INSERT INTO public.merchants (owner_id, slug, name)
SELECT owner.id, 'scale-shop-' || number, 'Scale Shop ' || number
FROM generate_series(601, 660) AS series(number)
JOIN public.users AS owner ON owner.phone_normalized = '+265000000' || number;

INSERT INTO public.reviews (merchant_id, reviewer_id, rating)
SELECT merchant.id, reviewer.id, 4
FROM public.merchants AS merchant
CROSS JOIN generate_series(301, 420) AS series(number)
JOIN public.users AS reviewer ON reviewer.phone_normalized = '+265000000' || number;

INSERT INTO public.review_tags (review_id, tag_id)
SELECT review.id, tag.id
FROM public.reviews AS review
CROSS JOIN public.tags AS tag
WHERE tag.kind = 'review' AND tag.code = 'clear_pricing';

COMMIT;
ANALYZE public.identifiers;
ANALYZE public.reports;
ANALYZE public.reviews;
