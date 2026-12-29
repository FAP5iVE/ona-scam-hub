BEGIN;

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000980', 'synthetic-hash') RETURNING id AS claimant \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000981', 'synthetic-hash', 'moderator') RETURNING id AS moderator \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key, status)
VALUES ('phone', '+265000000982', decode(repeat('ca', 32), 'hex'), 'HIGH_RISK')
RETURNING id AS identifier \gset
INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
VALUES (:identifier, :claimant, 'verified', now()) RETURNING id AS claim \gset

INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
VALUES (:identifier, :claim, :claimant, 'HIGH_RISK', repeat('x', 1000)) RETURNING id AS appeal \gset

SELECT CASE WHEN status = 'open' AND prior_status = 'HIGH_RISK' AND created_at = now()
    THEN 'PASS: new appeal records the prior status'
    ELSE 'FAIL: new appeal records the prior status' END
FROM public.appeals WHERE id = :appeal;

CREATE FUNCTION pg_temp.reject_appeal(
    original public.appeals, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.appeals', 'id')::regclass);
    INSERT INTO public.appeals OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

SELECT pg_temp.reject_appeal(appeals, cases.changes, cases.reason, cases.expected)
FROM public.appeals
CROSS JOIN (VALUES
    ('null appeal id', '23502 id', '{"id":null}'::jsonb),
    ('null identifier', '23502 identifier_id', '{"identifier_id":null}'),
    ('null claim', '23502 claim_id', '{"claim_id":null}'),
    ('null claimant', '23502 claimant_id', '{"claimant_id":null}'),
    ('null prior status', '23502 prior_status', '{"prior_status":null}'),
    ('null status', '23502 status', '{"status":null}'),
    ('null reason', '23502 reason', '{"reason":null}'),
    ('null creation time', '23502 created_at', '{"created_at":null}'),
    ('duplicate appeal id', '23505 pk_appeals_id', jsonb_build_object('id', :appeal, 'status', 'withdrawn')),
    ('missing identifier', '23503 fk_appeals_identifier', '{"identifier_id":-1}'),
    ('missing claim', '23503 fk_appeals_claim', '{"claim_id":-1,"status":"withdrawn"}'),
    ('missing claimant', '23503 fk_appeals_claimant', '{"claimant_id":-1,"status":"withdrawn"}'),
    ('missing queue claimant', '23503 fk_appeals_claimed_by',
        jsonb_build_object('status', 'withdrawn', 'claimed_by', -1, 'claimed_at', now(),
            'claim_expires_at', now() + interval '1 minute')),
    ('missing reviewer', '23503 fk_appeals_reviewed_by',
        jsonb_build_object('status', 'accepted', 'reviewed_by', -1, 'reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('UNDER_APPEAL as prior status', '23514 ck_appeals_prior_status', '{"prior_status":"UNDER_APPEAL"}'),
    ('unknown prior status', '23514 ck_appeals_prior_status', '{"prior_status":"INVALID"}'),
    ('unknown appeal status', '23514 ck_appeals_status', '{"status":"pending"}'),
    ('empty reason', '23514 ck_appeals_reason', '{"reason":""}'),
    ('whitespace-only reason', '23514 ck_appeals_reason', jsonb_build_object('reason', chr(9) || chr(10) || ' ')),
    ('long reason', '23514 ck_appeals_reason', jsonb_build_object('reason', repeat('x', 1001))),
    ('queue claim without expiry', '23514 ck_appeals_claim_fields',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now())),
    ('queue claim expiry equal to start', '23514 ck_appeals_claim_expiry',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now(), 'claim_expires_at', now())),
    ('partial review', '23514 ck_appeals_review_fields', jsonb_build_object('reviewed_by', :moderator)),
    ('untrimmed review note', '23514 ck_appeals_review_note',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', ' Synthetic decision')),
    ('self review', '23514 ck_appeals_review_not_self',
        jsonb_build_object('reviewed_by', :claimant, 'reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('acceptance without decision', '23514 ck_appeals_decision_required', '{"status":"accepted"}'),
    ('rejection without decision', '23514 ck_appeals_decision_required', '{"status":"rejected"}'),
    ('second open appeal', '23505 uq_appeals_open', '{}')
) AS cases (reason, expected, changes)
WHERE appeals.id = :appeal;

UPDATE public.appeals SET status = 'withdrawn' WHERE id = :appeal;

INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
VALUES (:identifier, :claim, :claimant, 'PENDING_REVIEW', 'Synthetic appeal')
RETURNING id AS reopened_appeal \gset

SELECT CASE WHEN :reopened_appeal <> :appeal
    THEN 'PASS: a withdrawn appeal releases the open slot'
    ELSE 'FAIL: a withdrawn appeal releases the open slot' END;

UPDATE public.appeals SET status = 'rejected', reviewed_by = :moderator,
    reviewed_at = now(), review_note = 'Synthetic rejection'
WHERE id = :reopened_appeal
RETURNING CASE WHEN reviewed_by = :moderator AND reviewed_at = now()
    THEN 'PASS: a rejection retains its decision'
    ELSE 'FAIL: a rejection retains its decision' END;

ROLLBACK;
