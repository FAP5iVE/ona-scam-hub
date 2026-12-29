CREATE TABLE public.appeals (
    id bigint GENERATED ALWAYS AS IDENTITY,
    identifier_id bigint NOT NULL,
    claim_id bigint NOT NULL,
    claimant_id bigint NOT NULL,
    prior_status text NOT NULL,
    status text NOT NULL DEFAULT 'open',
    reason text NOT NULL,
    claimed_by bigint,
    claimed_at timestamptz,
    claim_expires_at timestamptz,
    reviewed_by bigint,
    reviewed_at timestamptz,
    review_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_appeals_id PRIMARY KEY (id),
    CONSTRAINT fk_appeals_identifier FOREIGN KEY (identifier_id) REFERENCES public.identifiers (id) ON DELETE RESTRICT,
    CONSTRAINT fk_appeals_claim FOREIGN KEY (claim_id) REFERENCES public.identifier_claims (id) ON DELETE RESTRICT,
    CONSTRAINT fk_appeals_claimant FOREIGN KEY (claimant_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_appeals_claimed_by FOREIGN KEY (claimed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_appeals_reviewed_by FOREIGN KEY (reviewed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_appeals_prior_status CHECK (prior_status IN ('UNKNOWN', 'PENDING_REVIEW', 'HIGH_RISK', 'DELISTED')),
    CONSTRAINT ck_appeals_status CHECK (status IN ('open', 'accepted', 'rejected', 'withdrawn')),
    CONSTRAINT ck_appeals_reason CHECK (char_length(reason) <= 1000 AND reason ~ '[^[:space:]]'),
    CONSTRAINT ck_appeals_claim_fields CHECK (
        (claimed_by IS NULL) = (claimed_at IS NULL)
        AND (claimed_by IS NULL) = (claim_expires_at IS NULL)
    ),
    CONSTRAINT ck_appeals_claim_expiry CHECK (claim_expires_at > claimed_at),
    CONSTRAINT ck_appeals_review_fields CHECK (
        (reviewed_by IS NULL) = (reviewed_at IS NULL)
        AND (reviewed_by IS NULL) = (review_note IS NULL)
    ),
    CONSTRAINT ck_appeals_review_note CHECK (
        char_length(review_note) BETWEEN 1 AND 1000 AND review_note !~ '^[[:space:]]|[[:space:]]$'
    ),
    CONSTRAINT ck_appeals_review_not_self CHECK (reviewed_by <> claimant_id),
    CONSTRAINT ck_appeals_decision_required CHECK (status NOT IN ('accepted', 'rejected') OR reviewed_by IS NOT NULL)
);

CREATE UNIQUE INDEX uq_appeals_open ON public.appeals (identifier_id) WHERE status = 'open';

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
