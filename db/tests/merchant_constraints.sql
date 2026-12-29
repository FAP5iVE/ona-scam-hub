BEGIN;

INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000980', 'synthetic-hash', 'merchant') RETURNING id AS first_owner \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000981', 'synthetic-hash', 'merchant') RETURNING id AS second_owner \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000982', 'synthetic-hash', 'moderator') RETURNING id AS moderator \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key, status, last_flagged_at)
VALUES ('phone', '+265000000983', decode(repeat('b7', 32), 'hex'), 'HIGH_RISK', now())
RETURNING id AS shop_phone \gset

INSERT INTO public.merchants (owner_id, slug, name, description)
VALUES (:first_owner, 'synthetic-shop-a', 'Synthetic Shop A', repeat('x', 500))
RETURNING id AS first_shop \gset

SELECT CASE WHEN verification_status = 'unverified' AND badge = 'none'
        AND identifier_id IS NULL AND phone_verified_at IS NULL
        AND created_at = now() AND updated_at = now()
    THEN 'PASS: a new merchant starts unverified'
    ELSE 'FAIL: a new merchant starts unverified' END
FROM public.merchants WHERE id = :first_shop;

CREATE FUNCTION pg_temp.reject_merchant(
    original public.merchants, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.merchants', 'id')::regclass);
    original.slug := 'synthetic-shop-b';
    INSERT INTO public.merchants OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

SELECT pg_temp.reject_merchant(merchants, jsonb_build_object('owner_id', :second_owner) || changes, reason, expected)
FROM public.merchants
CROSS JOIN (VALUES
    ('duplicate owner', '23505 uq_merchants_owner', jsonb_build_object('owner_id', :first_owner)),
    ('duplicate slug', '23505 uq_merchants_slug', '{"slug":"synthetic-shop-a"}'),
    ('missing owner', '23503 fk_merchants_owner', '{"owner_id":-1}'),
    ('missing identifier', '23503 fk_merchants_identifier', '{"identifier_id":-1}'),
    ('reserved slug', '23514 ck_merchants_slug', '{"slug":"me"}'),
    ('uppercase slug', '23514 ck_merchants_slug', '{"slug":"Example-Shop"}'),
    ('adjacent slug hyphens', '23514 ck_merchants_slug', '{"slug":"example--shop"}'),
    ('leading slug hyphen', '23514 ck_merchants_slug', '{"slug":"-example-shop"}'),
    ('long slug', '23514 ck_merchants_slug', jsonb_build_object('slug', repeat('x', 49))),
    ('blank merchant name', '23514 ck_merchants_name', jsonb_build_object('name', E' \t')),
    ('long merchant name', '23514 ck_merchants_name', jsonb_build_object('name', repeat('x', 121))),
    ('long merchant description', '23514 ck_merchants_description', jsonb_build_object('description', repeat('x', 501))),
    ('unknown business verification status', '23514 ck_merchants_verification_status',
        '{"verification_status":"pending"}'),
    ('phone proof without an identifier', '23514 ck_merchants_phone_proof',
        jsonb_build_object('phone_verified_at', now())),
    ('verified business without phone proof', '23514 ck_merchants_business_proof',
        '{"verification_status":"verified"}'),
    ('phone badge without phone proof', '23514 ck_merchants_badge', '{"badge":"phone_verified"}'),
    ('business badge without phone proof', '23514 ck_merchants_badge',
        '{"badge":"business_verified","verification_status":"verified"}'),
    ('business badge without verified status', '23514 ck_merchants_badge',
        jsonb_build_object('identifier_id', :shop_phone, 'phone_verified_at', now(), 'badge', 'business_verified')),
    ('trusted badge without verified status', '23514 ck_merchants_badge',
        jsonb_build_object('identifier_id', :shop_phone, 'phone_verified_at', now(), 'badge', 'trusted')),
    ('unknown badge', '23514 ck_merchants_badge', '{"badge":"reviewed"}')
) AS cases (reason, expected, changes)
WHERE merchants.id = :first_shop;

INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
VALUES (:shop_phone, :first_owner, 'verified', now());

UPDATE public.merchants SET identifier_id = :shop_phone, phone_verified_at = now(), badge = 'phone_verified'
WHERE id = :first_shop
RETURNING CASE WHEN updated_at = statement_timestamp()
    THEN 'PASS: recording phone proof updates the merchant timestamp'
    ELSE 'FAIL: recording phone proof updates the merchant timestamp' END;

SELECT pg_temp.reject_merchant(merchants, jsonb_build_object('owner_id', :second_owner),
    'second verified merchant on one identifier', '23505 uq_merchants_verified_identifier')
FROM public.merchants WHERE id = :first_shop;

INSERT INTO public.merchants (owner_id, slug, name, identifier_id)
VALUES (:second_owner, 'synthetic-shop-b', 'Synthetic Shop B', :shop_phone)
RETURNING CASE WHEN phone_verified_at IS NULL AND badge = 'none'
    THEN 'PASS: an unverified merchant may share a pending identifier'
    ELSE 'FAIL: an unverified merchant may share a pending identifier' END;

INSERT INTO public.merchant_verifications (merchant_id, note)
VALUES (:first_shop, 'Synthetic verification request') RETURNING id AS first_request \gset

CREATE FUNCTION pg_temp.reject_merchant_verification(
    original public.merchant_verifications, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.merchant_verifications', 'id')::regclass);
    INSERT INTO public.merchant_verifications OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME;
    RETURN CASE WHEN SQLSTATE || ' ' || rejected_by = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || SQLSTATE || ' ' || rejected_by END;
END;
$$;

SELECT pg_temp.reject_merchant_verification(merchant_verifications, changes, reason, expected)
FROM public.merchant_verifications
CROSS JOIN (VALUES
    ('second pending merchant verification', '23505 uq_merchant_verifications_pending', '{}'::jsonb),
    ('unknown merchant', '23503 fk_merchant_verifications_merchant', '{"merchant_id":-1}'),
    ('unknown verification request status', '23514 ck_merchant_verifications_status', '{"status":"verified"}'),
    ('blank request note', '23514 ck_merchant_verifications_note', '{"note":" "}'),
    ('long request note', '23514 ck_merchant_verifications_note', jsonb_build_object('note', repeat('x', 1001))),
    ('claim missing timestamps', '23514 ck_merchant_verifications_claim_fields', jsonb_build_object('claimed_by', :moderator)),
    ('claim with no time remaining', '23514 ck_merchant_verifications_claim_expiry',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now(), 'claim_expires_at', now())),
    ('decision missing note', '23514 ck_merchant_verifications_review_fields',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now())),
    ('blank decision note', '23514 ck_merchant_verifications_review_note',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', '')),
    ('acceptance without decision details', '23514 ck_merchant_verifications_decision_required',
        '{"status":"accepted"}'),
    ('rejection without decision details', '23514 ck_merchant_verifications_decision_required',
        '{"status":"rejected"}')
) AS cases (reason, expected, changes)
WHERE merchant_verifications.id = :first_request;

UPDATE public.merchant_verifications
SET status = 'accepted', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic approval'
WHERE id = :first_request;

UPDATE public.merchants SET verification_status = 'verified', badge = 'business_verified'
WHERE id = :first_shop;

SELECT CASE WHEN status = 'HIGH_RISK'
    THEN 'PASS: merchant verification preserves lookup status'
    ELSE 'FAIL: merchant verification preserves lookup status' END
FROM public.identifiers WHERE id = :shop_phone;

INSERT INTO public.merchant_verifications (merchant_id, note)
VALUES (:first_shop, 'Synthetic follow-up verification')
RETURNING CASE WHEN status = 'pending' AND submitted_at = now() AND id <> :first_request
    THEN 'PASS: a decision releases the pending verification slot'
    ELSE 'FAIL: a decision releases the pending verification slot' END;

ROLLBACK;
