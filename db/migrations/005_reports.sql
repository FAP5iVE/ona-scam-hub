CREATE TABLE public.reports (
    id bigint GENERATED ALWAYS AS IDENTITY,
    reporter_id bigint NOT NULL,
    identifier_id bigint NOT NULL,
    brand_id bigint,
    cycle integer NOT NULL,
    channel text NOT NULL,
    description text,
    status text NOT NULL DEFAULT 'open',
    claimed_by bigint,
    claimed_at timestamptz,
    claim_expires_at timestamptz,
    reviewed_by bigint,
    reviewed_at timestamptz,
    review_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_reports_id PRIMARY KEY (id),
    CONSTRAINT fk_reports_reporter FOREIGN KEY (reporter_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reports_identifier FOREIGN KEY (identifier_id) REFERENCES public.identifiers (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reports_brand FOREIGN KEY (brand_id) REFERENCES public.brands (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reports_claimed_by FOREIGN KEY (claimed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reports_reviewed_by FOREIGN KEY (reviewed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_reports_cycle CHECK (cycle > 0),
    CONSTRAINT ck_reports_channel CHECK (channel IN ('mobile_money', 'call', 'sms', 'social', 'website', 'other')),
    CONSTRAINT ck_reports_description CHECK (char_length(description) <= 1000),
    CONSTRAINT ck_reports_status CHECK (status IN ('open', 'accepted', 'rejected', 'retracted', 'superseded')),
    CONSTRAINT ck_reports_claim_fields CHECK (
        (claimed_by IS NULL) = (claimed_at IS NULL)
        AND (claimed_by IS NULL) = (claim_expires_at IS NULL)
    ),
    CONSTRAINT ck_reports_claim_expiry CHECK (claim_expires_at > claimed_at),
    CONSTRAINT ck_reports_review_fields CHECK (
        (reviewed_by IS NULL) = (reviewed_at IS NULL)
        AND (reviewed_by IS NULL) = (review_note IS NULL)
    ),
    CONSTRAINT ck_reports_review_note CHECK (
        char_length(review_note) BETWEEN 1 AND 1000 AND review_note !~ '^[[:space:]]|[[:space:]]$'
    ),
    CONSTRAINT ck_reports_review_not_self CHECK (reviewed_by <> reporter_id),
    CONSTRAINT ck_reports_decision_required CHECK (status NOT IN ('accepted', 'rejected') OR reviewed_by IS NOT NULL)
);

CREATE UNIQUE INDEX uq_reports_counting ON public.reports (identifier_id, cycle, reporter_id)
WHERE status IN ('open', 'accepted');

CREATE TRIGGER reports_set_updated_at
BEFORE UPDATE ON public.reports
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.report_tags (
    report_id bigint NOT NULL,
    tag_id bigint NOT NULL,
    kind text NOT NULL DEFAULT 'scam',
    CONSTRAINT pk_report_tags PRIMARY KEY (report_id, tag_id),
    CONSTRAINT fk_report_tags_report FOREIGN KEY (report_id) REFERENCES public.reports (id) ON DELETE CASCADE,
    CONSTRAINT fk_report_tags_tag_kind FOREIGN KEY (tag_id, kind) REFERENCES public.tags (id, kind) ON DELETE RESTRICT,
    CONSTRAINT ck_report_tags_kind CHECK (kind = 'scam')
);

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
