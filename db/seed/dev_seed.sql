BEGIN;

-- D5 retains the tested defaults and does not overwrite an explicitly changed value.
UPDATE public.app_settings AS setting SET description = policy.description
FROM (VALUES
    ('anomaly_window_minutes', 10, 'Rolling submission window in minutes; includes bursts within five minutes'),
    ('anomaly_new_account_age_hours', 72, 'Account age in hours at submission below which an eligible reporter is new'),
    ('anomaly_new_reporter_threshold', 3, 'Distinct new eligible reporters in the window needed for an anomaly hold')
) AS policy(key, default_value, description)
WHERE setting.key = policy.key AND setting.value = policy.default_value
    AND setting.description IS DISTINCT FROM policy.description;

CREATE TEMP TABLE seed_users ON COMMIT DROP AS
SELECT n, '+2650000001' || lpad(n::text, 2, '0') AS phone,
    CASE WHEN n <= 6 THEN 'merchant' WHEN n <= 26 THEN 'reporter'
        WHEN n <= 29 THEN 'moderator' ELSE 'admin' END AS role,
    now() - CASE WHEN n BETWEEN 7 AND 9 THEN interval '48 hours'
        WHEN n = 10 THEN interval '6 hours' ELSE interval '14 days' END AS joined_at
FROM generate_series(1, 30) AS n;

INSERT INTO public.users (role, phone_normalized, password_hash, created_at, phone_verified_at)
SELECT role, phone,
    '$argon2id$v=19$m=65536,t=3,p=4$Af1nhrsRZB1VOFa8djLBMQ$02JOOHMx2rqhtEYnyh4V2bb/knaF0uz2wvbIeI/nFeI',
    joined_at, joined_at
FROM seed_users
ON CONFLICT (phone_normalized) WHERE phone_normalized IS NOT NULL DO NOTHING;

CREATE TEMP VIEW seed_accounts AS
SELECT seed.n, account.id, account.created_at
FROM seed_users AS seed JOIN public.users AS account ON account.phone_normalized = seed.phone;

CREATE TEMP TABLE seed_identifiers ON COMMIT DROP AS
SELECT n, CASE WHEN n <= 23 THEN 'phone' WHEN n = 24 THEN 'email'
    WHEN n = 25 THEN 'social' ELSE 'website' END AS kind,
    CASE WHEN n <= 23 THEN '+2650000002' || lpad(n::text, 2, '0')
        WHEN n = 24 THEN 'case024@example.test' WHEN n = 25 THEN 'x:synthetic_case025'
        ELSE 'case' || n::text || '.example.test' END AS canonical
FROM generate_series(1, 37) AS n;

INSERT INTO public.identifiers (type, normalized_value, lookup_key, status, cycle, locked_by, locked_at)
SELECT kind, canonical,
    public.hmac(convert_to(kind || ':' || canonical, 'UTF8'), convert_to(:'identifier_hmac_key', 'UTF8'), 'sha256'),
    CASE WHEN seed.n IN (10, 11) THEN 'DELISTED' ELSE 'UNKNOWN' END,
    1, CASE WHEN seed.n = 13 THEN staff.id END, CASE WHEN seed.n = 13 THEN now() END
FROM seed_identifiers AS seed CROSS JOIN seed_accounts AS staff
WHERE staff.n = 27
ON CONFLICT (lookup_key) DO NOTHING;

CREATE TEMP VIEW seed_targets AS
SELECT seed.n, identifier.id
FROM seed_identifiers AS seed JOIN public.identifiers AS identifier
    ON (identifier.type, identifier.normalized_value) = (seed.kind, seed.canonical);

INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
SELECT target.id, account.id, 'verified', now()
FROM (VALUES (8, 1), (10, 2), (11, 3), (12, 4), (13, 5), (4, 6)) AS proof(target_n, account_n)
JOIN seed_targets AS target ON target.n = proof.target_n
JOIN seed_accounts AS account ON account.n = proof.account_n
WHERE NOT EXISTS (
    SELECT 1 FROM public.identifier_claims AS saved
    WHERE saved.identifier_id = target.id AND saved.user_id = account.id AND saved.status = 'verified'
);

CREATE TEMP TABLE seed_reports ON COMMIT DROP AS
SELECT n AS target_n, reporter_n, 1 AS cycle, 'open'::text AS status, false AS daily
FROM (VALUES (2, 1), (3, 2), (4, 3), (5, 4), (6, 2), (7, 3), (12, 3), (13, 3)) AS target(n, count)
CROSS JOIN LATERAL generate_series(CASE WHEN n = 7 THEN 7 ELSE 12 END,
    CASE WHEN n = 7 THEN 6 + count ELSE 11 + count END) AS reporter_n
UNION ALL SELECT 6, 14, 1, 'rejected', false
UNION ALL SELECT 8, 1, 1, 'open', false
UNION ALL SELECT 9, 10, 1, 'open', false
UNION ALL SELECT n, reporter_n, 1, 'superseded', false
    FROM generate_series(10, 11) AS n CROSS JOIN generate_series(12, 14) AS reporter_n
UNION ALL SELECT 11, 12, 2, 'open', false
UNION ALL SELECT n, 11, 1, 'open', true FROM generate_series(14, 23) AS n;

INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel, status, description,
    created_at, reviewed_by, reviewed_at, review_note)
SELECT target.id, reporter.id, seed.cycle, 'mobile_money', seed.status, 'Synthetic payment request',
    CASE WHEN seed.target_n IN (7, 9) OR seed.daily THEN now()
        ELSE now() - (seed.reporter_n - 10) * interval '1 minute' END,
    CASE WHEN seed.status = 'rejected' THEN staff.id END,
    CASE WHEN seed.status = 'rejected' THEN now() END,
    CASE WHEN seed.status = 'rejected' THEN 'Synthetic rejection' END
FROM seed_reports AS seed JOIN seed_targets AS target ON target.n = seed.target_n
JOIN seed_accounts AS reporter ON reporter.n = seed.reporter_n
CROSS JOIN seed_accounts AS staff
WHERE staff.n = 27 AND NOT EXISTS (
    SELECT 1 FROM public.reports AS existing
    WHERE (existing.identifier_id, existing.reporter_id, existing.cycle, existing.status)
        = (target.id, reporter.id, seed.cycle, seed.status)
);

INSERT INTO public.report_tags (report_id, tag_id)
SELECT report.id, tag.id
FROM seed_reports AS seed JOIN seed_targets AS target ON target.n = seed.target_n
JOIN seed_accounts AS reporter ON reporter.n = seed.reporter_n
JOIN public.reports AS report ON (report.identifier_id, report.reporter_id, report.cycle, report.status)
    = (target.id, reporter.id, seed.cycle, seed.status)
JOIN public.tags AS tag ON tag.kind = 'scam' AND tag.code = 'payment_request'
ON CONFLICT DO NOTHING;

INSERT INTO public.appeals (identifier_id, claim_id, claimant_id, prior_status, status, reason,
    reviewed_by, reviewed_at, review_note)
SELECT target.id, claim.id, owner.id, 'HIGH_RISK', seed.status, 'Synthetic appeal',
    CASE WHEN seed.status <> 'open' THEN staff.id END,
    CASE WHEN seed.status <> 'open' THEN now() END,
    CASE WHEN seed.status <> 'open' THEN 'Synthetic decision' END
FROM (VALUES (10, 2, 'accepted'), (11, 3, 'accepted'), (12, 4, 'rejected'), (13, 5, 'open'))
    AS seed(target_n, account_n, status)
JOIN seed_targets AS target ON target.n = seed.target_n
JOIN seed_accounts AS owner ON owner.n = seed.account_n
JOIN public.identifier_claims AS claim ON (claim.identifier_id, claim.user_id) = (target.id, owner.id)
CROSS JOIN seed_accounts AS staff
WHERE staff.n = 27 AND claim.status = 'verified' AND NOT EXISTS (
    SELECT 1 FROM public.appeals AS existing
    WHERE (existing.identifier_id, existing.claim_id, existing.status) = (target.id, claim.id, seed.status)
);

SELECT public.recompute_identifier_status(id) FROM seed_targets ORDER BY n;

INSERT INTO public.merchants (owner_id, slug, name, identifier_id, phone_verified_at, badge)
SELECT account.id, 'synthetic-shop-' || account.n, 'Synthetic Shop ' || account.n,
    CASE WHEN account.n = 6 THEN target.id END, CASE WHEN account.n = 6 THEN now() END,
    CASE WHEN account.n = 6 THEN 'phone_verified' ELSE 'none' END
FROM seed_accounts AS account CROSS JOIN seed_targets AS target
WHERE account.n <= 6 AND target.n = 4
ON CONFLICT (owner_id) DO NOTHING;

INSERT INTO public.reviews (merchant_id, reviewer_id, rating)
SELECT merchant.id, reviewer.id, 4 + (reviewer.n % 2)
FROM seed_accounts AS owner JOIN public.merchants AS merchant ON merchant.owner_id = owner.id
CROSS JOIN seed_accounts AS reviewer
WHERE owner.n <= 6 AND reviewer.n IN (12, 13)
ON CONFLICT (merchant_id, reviewer_id) DO NOTHING;

INSERT INTO public.review_tags (review_id, tag_id)
SELECT review.id, tag.id FROM seed_accounts AS owner
JOIN public.merchants AS merchant ON merchant.owner_id = owner.id
JOIN public.reviews AS review ON review.merchant_id = merchant.id
JOIN seed_accounts AS reviewer ON reviewer.id = review.reviewer_id
JOIN public.tags AS tag ON tag.kind = 'review' AND tag.code = 'clear_pricing'
WHERE owner.n <= 6 AND reviewer.n IN (12, 13)
ON CONFLICT DO NOTHING;

DROP VIEW seed_targets;
DROP VIEW seed_accounts;
COMMIT;
