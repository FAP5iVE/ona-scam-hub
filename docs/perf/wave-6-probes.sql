-- Run against the disposable million-row seed with psql -X -v ON_ERROR_STOP=1.
\getenv identifier_hmac_key IDENTIFIER_HMAC_KEY
BEGIN;
SET LOCAL jit = off;
SET LOCAL plan_cache_mode = force_generic_plan;

\echo Lookup projection
PREPARE qa08_lookup (bytea) AS
SELECT projection.identifier_id, projection.status, projection.report_count,
       projection.tags, projection.last_flagged_at
FROM public.identifiers AS identifier
JOIN public.public_lookup_status AS projection ON projection.identifier_id = identifier.id
WHERE identifier.lookup_key = $1;
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE qa08_lookup(public.hmac(
    convert_to('website:bulk-10000.scale.example.test', 'UTF8'),
    convert_to(:'identifier_hmac_key', 'UTF8'), 'sha256'
));
DEALLOCATE qa08_lookup;

\echo Feed first page
EXPLAIN (ANALYZE, BUFFERS)
SELECT identifier_id, masked_identifier, type, status, report_count, tags, last_flagged_at
FROM public.public_recent_flags
ORDER BY last_flagged_at DESC, identifier_id DESC LIMIT 20;

\echo Report insert and recompute
SELECT id AS target FROM public.identifiers
WHERE normalized_value = 'bulk-10000.scale.example.test' \gset
SELECT id AS reporter FROM public.users
WHERE role = 'reporter' AND id NOT IN (
    SELECT reporter_id FROM public.reports WHERE identifier_id = :target
)
ORDER BY id LIMIT 1 \gset
EXPLAIN (ANALYZE, BUFFERS)
INSERT INTO public.reports (reporter_id, identifier_id, cycle, channel)
VALUES (:reporter, :target, 1, 'website')
ON CONFLICT (identifier_id, cycle, reporter_id) WHERE status IN ('open', 'accepted') DO NOTHING
RETURNING id;
EXPLAIN (ANALYZE, BUFFERS)
SELECT public.recompute_identifier_status(:target);

\echo Queue claim
EXPLAIN (ANALYZE, BUFFERS)
WITH candidate AS (
    SELECT queue.id FROM public.reports AS queue
    WHERE queue.status = 'open' AND queue.reporter_id <> :reporter
    AND (queue.claimed_by IS NULL OR queue.claim_expires_at <= statement_timestamp())
    ORDER BY queue.created_at, queue.id
    FOR UPDATE OF queue SKIP LOCKED LIMIT 1
)
UPDATE public.reports AS queue
SET claimed_by = :reporter, claimed_at = statement_timestamp(), claim_token = NULL,
    claim_expires_at = statement_timestamp()
        + make_interval(mins => public._status_setting('moderator_claim_minutes'))
FROM candidate WHERE queue.id = candidate.id
RETURNING queue.id, queue.claim_expires_at, queue.claim_token::text;

\echo Merchant profile and ratings
EXPLAIN (ANALYZE, BUFFERS)
SELECT profile.slug, profile.name, profile.description, profile.badge,
       profile.phone_status, ratings.review_count, ratings.average_rating
FROM public.public_merchant_profiles AS profile
JOIN public.merchants AS merchant ON merchant.slug = profile.slug
CROSS JOIN LATERAL (
    SELECT count(*) AS review_count, avg(review.rating) AS average_rating
    FROM public.public_published_reviews AS review WHERE review.merchant_id = merchant.id
) AS ratings
WHERE profile.slug = 'scale-shop-601';

\echo Merchant first review page
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, rating, tags, created_at, comment, reply FROM public.public_published_reviews
WHERE merchant_id = (SELECT id FROM public.merchants WHERE slug = 'scale-shop-601')
ORDER BY created_at DESC, id DESC LIMIT 20;
ROLLBACK;
