BEGIN;

WITH allowed(view_name, columns) AS (VALUES
    ('public_lookup_status', ARRAY['identifier_id', 'status', 'report_count', 'tags', 'last_flagged_at']),
    ('public_recent_flags', ARRAY['identifier_id', 'masked_identifier', 'type', 'status',
        'report_count', 'tags', 'last_flagged_at']),
    ('public_merchant_profiles', ARRAY['slug', 'name', 'description', 'badge', 'phone_status']),
    ('public_published_reviews', ARRAY['merchant_id', 'id', 'rating', 'tags', 'comment', 'reply', 'created_at'])
)
SELECT CASE WHEN array_agg(column_name::text ORDER BY ordinal_position) = allowed.columns
        AND NOT bool_or(column_name IN ('normalized_value', 'lookup_key'))
    THEN 'PASS: public columns for ' || allowed.view_name
    ELSE 'FAIL: public columns for ' || allowed.view_name END
FROM allowed
LEFT JOIN information_schema.columns ON table_schema = 'public' AND table_name = allowed.view_name
GROUP BY allowed.view_name, allowed.columns;

INSERT INTO public.users (phone_normalized, password_hash, created_at, phone_verified_at)
VALUES ('+265000000901', 'synthetic-hash', now() - interval '7 days', now()) RETURNING id AS first_user \gset
INSERT INTO public.users (phone_normalized, password_hash, created_at, phone_verified_at)
VALUES ('+265000000902', 'synthetic-hash', now() - interval '7 days', now()) RETURNING id AS second_user \gset
INSERT INTO public.users (phone_normalized, password_hash, created_at, phone_verified_at)
VALUES ('+265000000903', 'synthetic-hash', now() - interval '7 days', now()) RETURNING id AS third_user \gset
INSERT INTO public.users (phone_normalized, password_hash, phone_verified_at)
VALUES ('+265000000904', 'synthetic-hash', now()) RETURNING id AS young_user \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('phone', '+265000000905', decode(repeat('35', 32), 'hex')) RETURNING id AS flagged \gset

WITH filed AS (
    INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
    VALUES (:flagged, :first_user, 1, 'sms'), (:flagged, :second_user, 1, 'sms'),
        (:flagged, :third_user, 1, 'sms'), (:flagged, :young_user, 1, 'sms')
    RETURNING id, reporter_id
)
INSERT INTO public.report_tags (report_id, tag_id)
SELECT filed.id, tag.id FROM filed JOIN public.tags AS tag ON tag.kind = 'scam'
AND tag.code = CASE WHEN filed.reporter_id = :young_user THEN 'advance_fee' ELSE 'payment_request' END;

SELECT public.recompute_identifier_status(:flagged) AS risk \gset
SELECT CASE WHEN status = 'HIGH_RISK' AND report_count = 3 AND last_flagged_at IS NOT NULL
    AND jsonb_array_length(tags) = 1 AND tags -> 0 ->> 'code' = 'payment_request'
    AND masked_identifier = '+265 ******05'
    THEN 'PASS: recent flags mask the value and list distinct eligible tags'
    ELSE 'FAIL: recent flags mask the value and list distinct eligible tags' END
FROM public.public_recent_flags WHERE identifier_id = :flagged;

INSERT INTO public.identifiers (type, normalized_value, lookup_key, status, last_flagged_at, report_count)
VALUES ('website', 'removed.example.test', decode(repeat('36', 32), 'hex'), 'DELISTED', now(), 4)
RETURNING id AS delisted \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key, status, last_flagged_at, report_count)
VALUES ('website', 'appeal.example.test', decode(repeat('37', 32), 'hex'), 'UNDER_APPEAL', now(), 4)
RETURNING id AS appealed \gset
SELECT CASE WHEN count(*) = 2 AND bool_and(report_count IS NULL AND tags IS NULL AND last_flagged_at IS NULL)
    AND count(*) FILTER (WHERE identifier_id = :delisted AND status = 'UNKNOWN') = 1
    AND count(*) FILTER (WHERE identifier_id = :appealed AND status = 'UNDER_APPEAL') = 1
    AND NOT EXISTS (SELECT 1 FROM public.public_recent_flags WHERE identifier_id IN (:delisted, :appealed))
    THEN 'PASS: appeal and delisting suppress historical risk fields'
    ELSE 'FAIL: appeal and delisting suppress historical risk fields' END
FROM public.public_lookup_status WHERE identifier_id IN (:delisted, :appealed);

INSERT INTO public.merchants (owner_id, slug, name, identifier_id, phone_verified_at, badge)
VALUES (:first_user, 'synthetic-view-shop', 'Synthetic View Shop', :flagged, now(), 'phone_verified')
RETURNING id AS merchant \gset
INSERT INTO public.merchants (owner_id, slug, name, identifier_id)
VALUES (:second_user, 'unverified-view-shop', 'Unverified View Shop', :flagged);
SELECT CASE WHEN count(*) = 2
    AND count(*) FILTER (WHERE badge = 'phone_verified' AND phone_status = 'HIGH_RISK') = 1
    AND count(*) FILTER (WHERE badge = 'none' AND phone_status IS NULL) = 1
    THEN 'PASS: merchant verification preserves only the verified phone status association'
    ELSE 'FAIL: merchant verification preserves only the verified phone status association' END
FROM public.public_merchant_profiles WHERE slug IN ('synthetic-view-shop', 'unverified-view-shop');

INSERT INTO public.reviews (merchant_id, reviewer_id, rating, comment, comment_status, reviewed_by, reviewed_at, review_note)
VALUES (:merchant, :second_user, 4, 'Synthetic approved comment', 'accepted', :young_user, now(), 'Synthetic decision')
RETURNING id AS approved_review \gset
INSERT INTO public.reviews (merchant_id, reviewer_id, rating, comment, comment_status)
VALUES (:merchant, :third_user, 3, 'Synthetic pending comment', 'pending')
RETURNING id AS pending_review \gset
INSERT INTO public.reviews (merchant_id, reviewer_id, rating, published)
VALUES (:merchant, :young_user, 5, false);
INSERT INTO public.review_tags (review_id, tag_id)
SELECT :approved_review, id FROM public.tags WHERE kind = 'review' AND code = 'clear_pricing';
INSERT INTO public.review_replies (review_id, merchant_id, text)
VALUES (:approved_review, :merchant, 'Synthetic public reply');
SELECT CASE WHEN count(*) = 2 AND count(*) FILTER (WHERE id = :approved_review
    AND comment = 'Synthetic approved comment' AND reply = 'Synthetic public reply'
    AND tags->0->>'code' = 'clear_pricing') = 1
    AND count(*) FILTER (WHERE id = :pending_review AND comment IS NULL AND reply IS NULL AND tags = '[]') = 1
    THEN 'PASS: only published reviews and approved text are projected'
    ELSE 'FAIL: only published reviews and approved text are projected' END
FROM public.public_published_reviews WHERE merchant_id = :merchant;

ROLLBACK;
