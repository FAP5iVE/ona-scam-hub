BEGIN;

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000986', 'synthetic-hash') RETURNING id AS reporter \gset
INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000987', 'synthetic-hash', 'moderator') RETURNING id AS moderator \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('website', 'reports-constraints.example.test', decode(repeat('c8', 32), 'hex'))
RETURNING id AS identifier \gset

SELECT id AS brand FROM public.brands WHERE name = 'Example Bank' \gset
SELECT id AS scam_tag FROM public.tags WHERE kind = 'scam' AND code = 'payment_request' \gset
SELECT id AS review_tag FROM public.tags WHERE kind = 'review' AND code = 'clear_pricing' \gset

INSERT INTO public.reports (identifier_id, reporter_id, brand_id, cycle, channel, description)
VALUES (:identifier, :reporter, :brand, 1, 'mobile_money', repeat('x', 1000))
RETURNING id AS report \gset

SELECT CASE WHEN status = 'open' AND created_at = now() AND updated_at = now()
    THEN 'PASS: a new report starts open' ELSE 'FAIL: a new report starts open' END
FROM public.reports WHERE id = :report;

CREATE FUNCTION pg_temp.reject_report(
    original public.reports, changes jsonb, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    original.id := nextval(pg_get_serial_sequence('public.reports', 'id')::regclass);
    original.cycle := 2;
    INSERT INTO public.reports OVERRIDING SYSTEM VALUE
    SELECT * FROM jsonb_populate_record(original, changes);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

SELECT pg_temp.reject_report(reports, changes, reason, expected)
FROM public.reports
CROSS JOIN (VALUES
    ('null id', '23502 id', '{"id":null}'::jsonb),
    ('null reporter', '23502 reporter_id', '{"reporter_id":null}'),
    ('null identifier', '23502 identifier_id', '{"identifier_id":null}'),
    ('null cycle', '23502 cycle', '{"cycle":null}'),
    ('null channel', '23502 channel', '{"channel":null}'),
    ('null status', '23502 status', '{"status":null}'),
    ('null creation time', '23502 created_at', '{"created_at":null}'),
    ('null update time', '23502 updated_at', '{"updated_at":null}'),
    ('duplicate report id', '23505 pk_reports_id', jsonb_build_object('id', :report)),
    ('missing reporter', '23503 fk_reports_reporter', '{"reporter_id":-1}'),
    ('missing identifier', '23503 fk_reports_identifier', '{"identifier_id":-1}'),
    ('missing brand', '23503 fk_reports_brand', '{"brand_id":-1}'),
    ('missing claimant', '23503 fk_reports_claimed_by',
        jsonb_build_object('claimed_by', -1, 'claimed_at', now(), 'claim_expires_at', now() + interval '1 minute')),
    ('missing reviewer', '23503 fk_reports_reviewed_by',
        jsonb_build_object('reviewed_by', -1, 'reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('nonpositive cycle', '23514 ck_reports_cycle', '{"cycle":0}'),
    ('unknown channel', '23514 ck_reports_channel', '{"channel":"unknown"}'),
    ('long description', '23514 ck_reports_description', jsonb_build_object('description', repeat('x', 1001))),
    ('unknown status', '23514 ck_reports_status', '{"status":"pending"}'),
    ('claimant without times', '23514 ck_reports_claim_fields', jsonb_build_object('claimed_by', :moderator)),
    ('claim time without claimant', '23514 ck_reports_claim_fields',
        jsonb_build_object('claimed_at', now(), 'claim_expires_at', now() + interval '1 minute')),
    ('claim without expiry', '23514 ck_reports_claim_fields',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now())),
    ('claim expiry equal to claim time', '23514 ck_reports_claim_expiry',
        jsonb_build_object('claimed_by', :moderator, 'claimed_at', now(), 'claim_expires_at', now())),
    ('reviewer without decision details', '23514 ck_reports_review_fields',
        jsonb_build_object('reviewed_by', :moderator)),
    ('decision without reviewer', '23514 ck_reports_review_fields',
        jsonb_build_object('reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('decision without note', '23514 ck_reports_review_fields',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now())),
    ('blank review note', '23514 ck_reports_review_note',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', '')),
    ('untrimmed review note', '23514 ck_reports_review_note',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', ' Synthetic decision ')),
    ('long review note', '23514 ck_reports_review_note',
        jsonb_build_object('reviewed_by', :moderator, 'reviewed_at', now(), 'review_note', repeat('x', 1001))),
    ('self review', '23514 ck_reports_review_not_self',
        jsonb_build_object('reviewed_by', :reporter, 'reviewed_at', now(), 'review_note', 'Synthetic decision')),
    ('acceptance without decision', '23514 ck_reports_decision_required', '{"status":"accepted"}'),
    ('rejection without decision', '23514 ck_reports_decision_required', '{"status":"rejected"}'),
    ('second counting report while open', '23505 uq_reports_counting', '{"cycle":1}')
) AS cases (reason, expected, changes)
WHERE reports.id = :report;

UPDATE public.reports SET claimed_by = :moderator, claimed_at = now(), claim_expires_at = now() + interval '15 minutes'
WHERE id = :report
RETURNING CASE WHEN updated_at = statement_timestamp()
    THEN 'PASS: claim sets the update time' ELSE 'FAIL: claim sets the update time' END;

UPDATE public.reports
SET status = 'accepted', reviewed_by = :moderator, reviewed_at = now(), review_note = 'Synthetic decision',
    claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE id = :report;

SELECT pg_temp.reject_report(reports, '{"cycle":1}', 'second counting report while accepted', '23505 uq_reports_counting')
FROM public.reports WHERE id = :report;

UPDATE public.reports SET status = 'rejected' WHERE id = :report;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:identifier, :reporter, 1, 'call') RETURNING id AS refiled_report \gset
SELECT CASE WHEN :refiled_report <> :report THEN 'PASS: rejection permits a fresh report'
    ELSE 'FAIL: rejection permits a fresh report' END;

UPDATE public.reports SET status = 'retracted' WHERE id = :refiled_report;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
VALUES (:identifier, :reporter, 1, 'sms')
RETURNING CASE WHEN id <> :report AND id <> :refiled_report THEN 'PASS: retraction permits a fresh report'
    ELSE 'FAIL: retraction permits a fresh report' END;

INSERT INTO public.report_tags (report_id, tag_id) VALUES (:report, :scam_tag)
RETURNING CASE WHEN kind = 'scam' THEN 'PASS: report tags default to scam'
    ELSE 'FAIL: report tags default to scam' END;

CREATE FUNCTION pg_temp.reject_report_tag(
    target_report bigint, tag bigint, tag_kind text, reason text, expected text
) RETURNS text LANGUAGE plpgsql AS $$
DECLARE
    rejected_by text;
    rejected_column text;
    actual text;
BEGIN
    INSERT INTO public.report_tags (report_id, tag_id, kind) VALUES (target_report, tag, tag_kind);
    RETURN 'FAIL: accepted ' || reason;
EXCEPTION WHEN integrity_constraint_violation THEN
    GET STACKED DIAGNOSTICS rejected_by = CONSTRAINT_NAME, rejected_column = COLUMN_NAME;
    actual := SQLSTATE || ' ' || CASE WHEN SQLSTATE = '23502' THEN rejected_column ELSE rejected_by END;
    RETURN CASE WHEN actual = expected THEN 'PASS: rejects ' || reason
        ELSE 'FAIL: ' || reason || ' returned ' || actual END;
END;
$$;

SELECT pg_temp.reject_report_tag(target_report, tag, tag_kind, reason, expected)
FROM (VALUES
    (NULL::bigint, :scam_tag, 'scam', 'null tag report', '23502 report_id'),
    (:report, NULL::bigint, 'scam', 'null tag', '23502 tag_id'),
    (:report, :review_tag, NULL, 'null tag kind', '23502 kind'),
    (:report, :scam_tag, 'scam', 'duplicate report tag', '23505 pk_report_tags'),
    (-1, :scam_tag, 'scam', 'missing tag report', '23503 fk_report_tags_report'),
    (:report, -1, 'scam', 'missing tag', '23503 fk_report_tags_tag_kind'),
    (:report, :review_tag, 'scam', 'review tag labelled as scam', '23503 fk_report_tags_tag_kind'),
    (:report, :review_tag, 'review', 'review tag on report', '23514 ck_report_tags_kind')
) AS cases (target_report, tag, tag_kind, reason, expected);

DELETE FROM public.reports WHERE id = :report;
SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM public.report_tags WHERE report_id = :report)
    THEN 'PASS: deleting a report removes its tag links' ELSE 'FAIL: deleting a report removes its tag links' END;

ROLLBACK;
