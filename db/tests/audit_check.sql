BEGIN;

INSERT INTO public.users (phone_normalized, password_hash)
VALUES ('+265000000964', 'synthetic-hash') RETURNING id AS actor \gset

SELECT CASE WHEN count(*) = 1 AND bool_and(actor_id IS NULL AND request_id IS NULL)
    THEN 'PASS: unset audit context stores null'
    ELSE 'FAIL: unset audit context stores null' END
FROM public.audit_log WHERE target_type = 'users' AND target_id = :actor AND action = 'insert';

SELECT set_config('app.actor_id', :'actor', true) AS audit_actor,
    set_config('app.request_id', 'audit-check-context', true) AS audit_request \gset

INSERT INTO public.users (phone_normalized, password_hash, role)
VALUES ('+265000000965', 'synthetic-hash', 'merchant') RETURNING id AS owner_id \gset
INSERT INTO public.identifiers (type, normalized_value, lookup_key)
VALUES ('phone', '+265000000966', decode(repeat('a9', 32), 'hex')) RETURNING id AS identifier \gset
INSERT INTO public.identifier_claims (identifier_id, user_id)
VALUES (:identifier, :owner_id) RETURNING id AS claim \gset
INSERT INTO public.reports (reporter_id, identifier_id, cycle, channel)
VALUES (:actor, :identifier, 1, 'sms') RETURNING id AS report \gset
INSERT INTO public.merchants (owner_id, slug, name)
VALUES (:owner_id, 'synthetic-audit-shop', 'Synthetic Audit Shop') RETURNING id AS merchant \gset
INSERT INTO public.merchant_verifications (merchant_id, note)
VALUES (:merchant, 'Synthetic verification request') RETURNING id AS verification \gset
INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, reason)
VALUES (:identifier, :claim, :owner_id, 'PENDING_REVIEW', 'Synthetic appeal reason') RETURNING id AS appeal \gset
INSERT INTO public.reviews (merchant_id, reviewer_id, rating)
VALUES (:merchant, :actor, 4) RETURNING id AS review \gset
INSERT INTO public.evidence_files (report_id, uploader_id, storage_key, mime_type, size_bytes)
VALUES (:report, :actor, '09bac001', 'image/png', 1) RETURNING id AS evidence \gset

UPDATE public.users SET phone_verified_at = now() WHERE id = :owner_id;
UPDATE public.identifiers SET status = 'PENDING_REVIEW', report_count = 1 WHERE id = :identifier;
UPDATE public.identifier_claims SET status = 'verified', verified_at = now() WHERE id = :claim;
UPDATE public.reports SET description = 'Synthetic report description' WHERE id = :report;
UPDATE public.merchants SET description = 'Synthetic merchant description' WHERE id = :merchant;
UPDATE public.merchant_verifications SET note = 'Synthetic updated verification note' WHERE id = :verification;
UPDATE public.appeals SET status = 'withdrawn' WHERE id = :appeal;
UPDATE public.reviews SET rating = 5 WHERE id = :review;
UPDATE public.evidence_files SET size_bytes = 2 WHERE id = :evidence;

DELETE FROM public.evidence_files WHERE id = :evidence;
DELETE FROM public.reviews WHERE id = :review;
DELETE FROM public.appeals WHERE id = :appeal;
DELETE FROM public.merchant_verifications WHERE id = :verification;
DELETE FROM public.merchants WHERE id = :merchant;
DELETE FROM public.reports WHERE id = :report;
DELETE FROM public.identifier_claims WHERE id = :claim;
DELETE FROM public.identifiers WHERE id = :identifier;
DELETE FROM public.users WHERE id = :owner_id;

SELECT CASE WHEN count(history.id) = 1
    THEN 'PASS: captures actor and request for ' || operation.action || ' on ' || target.target_type
    ELSE 'FAIL: expected one audit row for ' || operation.action || ' on ' || target.target_type END
FROM (VALUES
    ('users', :owner_id::bigint),
    ('identifiers', :identifier),
    ('identifier_claims', :claim),
    ('reports', :report),
    ('merchants', :merchant),
    ('merchant_verifications', :verification),
    ('appeals', :appeal),
    ('reviews', :review),
    ('evidence_files', :evidence)
) AS target (target_type, target_id)
CROSS JOIN (VALUES ('insert'), ('update'), ('delete')) AS operation (action)
LEFT JOIN public.audit_log AS history ON history.target_type = target.target_type
    AND history.target_id = target.target_id AND history.action = operation.action
    AND history.actor_id = :actor AND history.request_id = 'audit-check-context' AND history.occurred_at = now()
GROUP BY target.target_type, operation.action
ORDER BY target.target_type, operation.action;

SELECT CASE WHEN count(*) = 27 THEN 'PASS: no extra events for the audited request'
    ELSE 'FAIL: no extra events for the audited request' END
FROM public.audit_log WHERE request_id = 'audit-check-context';

SAVEPOINT provisional_write;
SELECT set_config('app.request_id', 'audit-check-rolled-back', true) AS provisional_request \gset
UPDATE public.users SET is_active = false WHERE id = :actor;
ROLLBACK TO SAVEPOINT provisional_write;

SELECT CASE WHEN NOT EXISTS (SELECT FROM public.audit_log WHERE request_id = 'audit-check-rolled-back')
        AND EXISTS (SELECT FROM public.users WHERE id = :actor AND is_active)
    THEN 'PASS: rolling back a write rolls back its audit row'
    ELSE 'FAIL: rolling back a write rolls back its audit row' END;

SELECT set_config('app.actor_id', '', true) AS audit_actor,
    set_config('app.request_id', '', true) AS audit_request \gset
DELETE FROM public.users WHERE id = :actor;

SELECT CASE WHEN EXISTS (
        SELECT FROM public.audit_log
        WHERE target_type = 'users' AND action = 'delete' AND target_id = :actor
            AND actor_id IS NULL AND request_id IS NULL
    ) THEN 'PASS: empty audit context stores null'
    ELSE 'FAIL: empty audit context stores null' END;

SELECT CASE WHEN count(*) = 27 THEN 'PASS: audit retains the historical actor after account removal'
    ELSE 'FAIL: audit retains the historical actor after account removal' END
FROM public.audit_log WHERE actor_id = :actor AND request_id = 'audit-check-context';

CREATE FUNCTION pg_temp.reject_audit_change(operation text, entry bigint) RETURNS text
LANGUAGE plpgsql AS $$
BEGIN
    CASE operation
        WHEN 'update' THEN UPDATE public.audit_log SET request_id = NULL WHERE id = entry;
        WHEN 'delete' THEN DELETE FROM public.audit_log WHERE id = entry;
        WHEN 'truncate' THEN TRUNCATE public.audit_log;
    END CASE;
    RETURN 'FAIL: accepted audit ' || operation;
EXCEPTION WHEN object_not_in_prerequisite_state THEN
    RETURN 'PASS: rejects audit ' || operation;
END;
$$;

SELECT pg_temp.reject_audit_change(operation, sample.id)
FROM (VALUES ('update'), ('delete'), ('truncate')) AS operations (operation)
CROSS JOIN (
    SELECT id FROM public.audit_log WHERE request_id = 'audit-check-context' ORDER BY id LIMIT 1
) AS sample;

SELECT CASE WHEN NOT EXISTS (
    SELECT FROM pg_catalog.pg_class AS relation
    CROSS JOIN LATERAL pg_catalog.aclexplode(coalesce(relation.relacl, acldefault('r', relation.relowner))) AS permission
    WHERE relation.oid = 'public.audit_log'::regclass AND permission.grantee <> relation.relowner
        AND permission.privilege_type IN ('INSERT', 'UPDATE', 'DELETE', 'TRUNCATE')
)
    THEN 'PASS: audit writes are reserved to the owner'
    ELSE 'FAIL: audit writes are reserved to the owner' END;

SELECT CASE WHEN procedure.prosecdef AND NOT EXISTS (
    SELECT FROM pg_catalog.aclexplode(coalesce(procedure.proacl, acldefault('f', procedure.proowner))) AS permission
    WHERE permission.grantee <> procedure.proowner AND permission.privilege_type = 'EXECUTE'
)
    THEN 'PASS: audit trigger can append without exposing privileged execution'
    ELSE 'FAIL: audit trigger can append without exposing privileged execution' END
FROM pg_catalog.pg_proc AS procedure WHERE procedure.oid = 'public.audit_row_change()'::regprocedure;

ROLLBACK;
