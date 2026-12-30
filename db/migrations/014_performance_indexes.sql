-- C2 reads the newest HIGH_RISK flags without sorting other statuses.
CREATE INDEX ix_identifiers_high_risk_keyset ON public.identifiers (last_flagged_at DESC, id DESC)
WHERE status = 'HIGH_RISK';

-- A5 and B1 read counting reports by identifier and cycle.
CREATE INDEX ix_reports_active_cycle ON public.reports (identifier_id, cycle, created_at DESC, id DESC)
WHERE status IN ('open', 'accepted');

-- Personal report history reads one reporter's newest rows.
CREATE INDEX ix_reports_reporter_history ON public.reports (reporter_id, created_at DESC, id DESC);

-- C3 and B5 claim the oldest open reports and check lease expiry at query time.
CREATE INDEX ix_reports_open_queue ON public.reports (created_at ASC, id ASC)
WHERE status = 'open';

-- Public merchant reviews read published rows newest first for a single merchant.
CREATE INDEX ix_reviews_published_merchant ON public.reviews (merchant_id, created_at DESC, id DESC)
WHERE published;

-- C4 is an internal look-alike demonstration limited to website identifiers.
CREATE INDEX ix_identifiers_website_similarity ON public.identifiers USING gin (normalized_value gin_trgm_ops)
WHERE type = 'website';

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
