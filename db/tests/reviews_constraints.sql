BEGIN;

INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000973', 'synthetic-hash', 'merchant') RETURNING id AS owner_id \gset
INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000974', 'synthetic-hash') RETURNING id AS first_reviewer \gset
INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000975', 'synthetic-hash') RETURNING id AS second_reviewer \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000976', 'synthetic-hash', 'moderator') RETURNING id AS moderator \gset
INSERT INTO public.merchants (owner_id, slug, name)
VALUES (:owner_id, 'review-test-shop', 'Review Test Shop') RETURNING id AS merchant \gset

SELECT id AS review_tag FROM public.tags WHERE kind = 'review' AND code = 'clear_pricing' \gset
SELECT id AS scam_tag FROM public.tags WHERE kind = 'scam' AND code = 'impersonation' \gset

INSERT INTO public.reviews (merchant_id, reviewer_id, rating)
VALUES (:merchant, :first_reviewer, 1) RETURNING id AS review \gset

SELECT CASE WHEN rating = 1 AND published AND comment IS NULL AND comment_status = 'none'
        AND created_at = now() AND updated_at = now()
    THEN 'PASS: a rating can publish without a comment'
    ELSE 'FAIL: a rating can publish without a comment' END
FROM public.reviews WHERE id = :review;

CREATE FUNCTION pg_temp.reject_review(
    original public.reviews, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.reviews', 'id')::regclass);
    INSERT INTO public.reviews OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_review(reviews, jsonb_build_object('reviewer_id', :second_reviewer) || changes, reason, expected)
FROM public.reviews
CROSS JOIN (VALUES
    ('a second review by the same reviewer and merchant', '23505 uq_reviews_merchant_reviewer',
        jsonb_build_object('reviewer_id', :first_reviewer)),
    ('unknown merchant', '23503 fk_reviews_merchant', '{"merchant_id":-1}'),
    ('unknown reviewer', '23503 fk_reviews_reviewer', '{"reviewer_id":-1}'),
    ('rating below one', '23514 ck_reviews_rating', '{"rating":0}'),
    ('rating above five', '23514 ck_reviews_rating', '{"rating":6}'),
    ('comment longer than 280 characters', '23514 ck_reviews_comment',
        jsonb_build_object('comment', repeat('x', 281), 'comment_status', 'pending')),
    ('unknown comment state', '23514 ck_reviews_comment_status',
        '{"comment":"Synthetic comment","comment_status":"open"}'),
    ('pending state without a comment', '23514 ck_reviews_comment_presence', '{"comment_status":"pending"}'),
    ('none state with a comment', '23514 ck_reviews_comment_presence', '{"comment":"Synthetic comment"}'),
    ('claim missing timestamps', '23514 ck_reviews_claim_fields',
        jsonb_build_object('comment', 'Synthetic comment', 'comment_status', 'pending', 'claimed_by', :moderator)),
    ('claim without an expiry window', '23514 ck_reviews_claim_expiry',
        jsonb_build_object('comment', 'Synthetic comment', 'comment_status', 'pending',
            'claimed_by', :moderator, 'claimed_at', now(), 'claim_expires_at', now())),
    ('claim on a rating without a comment', '23514 ck_reviews_claim_pending',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now(), 'claim_expires_at', now() + interval '1 minute')),
    ('decision without a review note', '23514 ck_reviews_review_fields',
        jsonb_build_object('comment', 'Synthetic comment', 'comment_status', 'accepted',
            'reviewed_by', :moderator, 'reviewed_at', now())),
    ('decision with a blank review note', '23514 ck_reviews_review_note',
        jsonb_build_object('comment', 'Synthetic comment', 'comment_status', 'accepted',
            'reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', ' ')),
    ('moderator deciding their own comment', '23514 ck_reviews_review_not_self',
        jsonb_build_object('reviewer_id', :moderator, 'comment', 'Synthetic comment', 'comment_status', 'accepted',
            'reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('accepted comment without a decision', '23514 ck_reviews_decision_state',
        '{"comment":"Synthetic comment","comment_status":"accepted"}'),
    ('decision on a still-pending comment', '23514 ck_reviews_decision_state',
        jsonb_build_object('comment', 'Synthetic comment', 'comment_status', 'pending',
            'reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', 'Synthetic decision'))
) AS cases (reason, expected, changes)
WHERE reviews.id = :review;

INSERT INTO public.reviews (
    merchant_id, reviewer_id, rating, comment, comment_status, claimed_by, claimed_at, claim_expires_at
) VALUES (
    :merchant, :second_reviewer, 5, repeat('x', 280), 'pending', :moderator, now(), now() + interval '15 minutes'
) RETURNING id AS pending_review \gset

UPDATE public.reviews
SET comment_status = 'accepted', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic approval',
    claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE id = :pending_review
RETURNING CASE WHEN updated_at = statement_timestamp() AND rating = 5 AND published
    THEN 'PASS: a decision can approve a comment while preserving the published rating'
    ELSE 'FAIL: a decision can approve a comment while preserving the published rating' END;

INSERT INTO public.review_tags (review_id, tag_id) VALUES (:review, :review_tag)
RETURNING CASE WHEN kind = 'review' THEN 'PASS: tags on reviews default to review kind'
    ELSE 'FAIL: tags on reviews default to review kind' END;

CREATE FUNCTION pg_temp.reject_review_tag(
    parent_review bigint, tag bigint, tag_kind text, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.review_tags (review_id, tag_id, kind) VALUES (parent_review, tag, tag_kind);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_review_tag(:review, :scam_tag, 'scam', 'scam tag on a review', '23514 ck_review_tags_kind');
SELECT pg_temp.reject_review_tag(:review, :scam_tag, 'review',
    'scam tag disguised as a review tag', '23503 fk_review_tags_tag_kind');
SELECT pg_temp.reject_review_tag(:review, :review_tag, 'review', 'duplicate review tag', '23505 pk_review_tags');

DELETE FROM public.reviews WHERE id = :review;
SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM public.review_tags WHERE review_id = :review)
    THEN 'PASS: deleting a review removes its tag links'
    ELSE 'FAIL: deleting a review removes its tag links' END;

INSERT INTO public.review_replies (review_id, merchant_id, text)
VALUES (:pending_review, :merchant, repeat('x', 280))
RETURNING CASE WHEN char_length(text) = 280 AND created_at = now()
    THEN 'PASS: a merchant can store one reply up to 280 characters'
    ELSE 'FAIL: a merchant can store one reply up to 280 characters' END;

CREATE FUNCTION pg_temp.reject_review_reply(
    parent_review bigint, parent_merchant bigint, reply text, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    INSERT INTO public.review_replies (review_id, merchant_id, text)
    VALUES (parent_review, parent_merchant, reply);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_review_reply(:pending_review, :merchant, 'Synthetic second reply',
    'second reply to the same review', '23505 pk_review_replies_review');
SELECT pg_temp.reject_review_reply(:pending_review, :merchant, E' \t',
    'blank reply', '23514 ck_review_replies_text');
SELECT pg_temp.reject_review_reply(:pending_review, :merchant, repeat('x', 281),
    'reply longer than 280 characters', '23514 ck_review_replies_text');
SELECT pg_temp.reject_review_reply(:review, :merchant, 'Synthetic reply',
    'reply to a missing review', '23503 fk_review_replies_review');

ROLLBACK;
