-- Run with psql -X -v ON_ERROR_STOP=1 -f db/queries/c_scale.sql on the disposable scale database.
-- Supply IDENTIFIER_HMAC_KEY in the environment. Never print it or the generated digest.
\getenv identifier_hmac_key IDENTIFIER_HMAC_KEY

BEGIN;
SET LOCAL jit = off;
SET LOCAL pg_trgm.similarity_threshold = 0.75;

-- C1: exactly one row for the one seeded onapay.example.test identifier.
-- A generic plan keeps the bound key out of EXPLAIN even when it uses the unique index.
SET LOCAL plan_cache_mode = force_generic_plan;
PREPARE scale_exact (bytea) AS
SELECT id FROM public.identifiers WHERE lookup_key = $1;

\echo C1 index-backed
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE scale_exact(public.hmac(convert_to('website:onapay.example.test', 'UTF8'),
    convert_to(:'identifier_hmac_key', 'UTF8'), 'sha256'));

SET LOCAL enable_indexscan = off;
SET LOCAL enable_indexonlyscan = off;
SET LOCAL enable_bitmapscan = off;
DISCARD PLANS;
\echo C1 sequential control
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE scale_exact(public.hmac(convert_to('website:onapay.example.test', 'UTF8'),
    convert_to(:'identifier_hmac_key', 'UTF8'), 'sha256'));

DEALLOCATE scale_exact;
SET LOCAL enable_indexscan = on;
SET LOCAL enable_indexonlyscan = on;
SET LOCAL enable_bitmapscan = on;

-- C2: 20 rows from the 100 HIGH_RISK identifiers. The cursor is newer than all seeded flags.
\echo C2 recent flags
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, last_flagged_at FROM public.identifiers
WHERE status = 'HIGH_RISK' AND (last_flagged_at, id) < ('2027-01-01 00:00:00+00', 9223372036854775807)
ORDER BY last_flagged_at DESC, id DESC LIMIT 20;

-- C3: the oldest 20 unclaimed rows out of 20,300 open reports. Release locks on rollback.
\echo C3 open queue
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM public.reports
WHERE status = 'open' AND (claim_expires_at IS NULL OR claim_expires_at <= now())
ORDER BY created_at ASC, id ASC LIMIT 20 FOR UPDATE SKIP LOCKED;

-- C4: four planted website rows match, including the different onapay-help synthetic site.
\echo C4 website similarity
EXPLAIN (ANALYZE, BUFFERS)
SELECT normalized_value FROM public.identifiers
WHERE type = 'website' AND normalized_value % 'onapay.example.test'
ORDER BY similarity(normalized_value, 'onapay.example.test') DESC, normalized_value;

-- One flagged identifier has exactly three open reports in cycle one.
SELECT id AS active_identifier FROM public.identifiers
WHERE lookup_key = public.hmac(convert_to('website:bulk-10000.scale.example.test', 'UTF8'),
    convert_to(:'identifier_hmac_key', 'UTF8'), 'sha256') \gset
\echo Active cycle
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM public.reports
WHERE identifier_id = :active_identifier
AND cycle = 1 AND status IN ('open', 'accepted')
ORDER BY created_at DESC, id DESC;

-- Each reporter in this fixture authored more than 20 reports.
\echo Reporter history
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM public.reports
WHERE reporter_id = (SELECT id FROM public.users WHERE phone_normalized = '+265000000301')
ORDER BY created_at DESC, id DESC LIMIT 20;

-- Each of the 60 merchants has 120 published reviews.
\echo Published reviews
EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM public.reviews
WHERE merchant_id = (SELECT id FROM public.merchants WHERE slug = 'scale-shop-601') AND published
ORDER BY created_at DESC, id DESC LIMIT 20;
ROLLBACK;
