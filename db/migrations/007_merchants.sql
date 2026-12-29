CREATE TABLE public.merchants (
    id bigint GENERATED ALWAYS AS IDENTITY,
    owner_id bigint NOT NULL,
    slug text NOT NULL,
    name text NOT NULL,
    description text,
    identifier_id bigint,
    phone_verified_at timestamptz,
    verification_status text NOT NULL DEFAULT 'unverified',
    badge text NOT NULL DEFAULT 'none',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_merchants_id PRIMARY KEY (id),
    CONSTRAINT fk_merchants_owner FOREIGN KEY (owner_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_merchants_identifier FOREIGN KEY (identifier_id)
        REFERENCES public.identifiers (id) ON DELETE RESTRICT,
    CONSTRAINT uq_merchants_owner UNIQUE (owner_id),
    CONSTRAINT uq_merchants_slug UNIQUE (slug),
    CONSTRAINT ck_merchants_slug CHECK (
        char_length(slug) BETWEEN 3 AND 48 AND slug COLLATE "C" ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND slug <> 'me'
    ),
    CONSTRAINT ck_merchants_name CHECK (char_length(name) <= 120 AND name ~ '[^[:space:]]'),
    CONSTRAINT ck_merchants_description CHECK (char_length(description) <= 500),
    CONSTRAINT ck_merchants_verification_status CHECK (verification_status IN ('unverified', 'verified')),
    CONSTRAINT ck_merchants_phone_proof CHECK (phone_verified_at IS NULL OR identifier_id IS NOT NULL),
    CONSTRAINT ck_merchants_business_proof CHECK (verification_status <> 'verified' OR phone_verified_at IS NOT NULL),
    CONSTRAINT ck_merchants_badge CHECK (
        badge = 'none'
        OR (badge = 'phone_verified' AND phone_verified_at IS NOT NULL)
        OR (badge IN ('business_verified', 'trusted') AND verification_status = 'verified'
            AND phone_verified_at IS NOT NULL)
    )
);

-- The verification transaction checks the active claim under the same identifier lock used for claim updates.
CREATE UNIQUE INDEX uq_merchants_verified_identifier ON public.merchants (identifier_id)
WHERE phone_verified_at IS NOT NULL;

CREATE TRIGGER merchants_set_updated_at
BEFORE UPDATE ON public.merchants
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.merchant_verifications (
    id bigint GENERATED ALWAYS AS IDENTITY,
    merchant_id bigint NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    submitted_at timestamptz NOT NULL DEFAULT now(),
    note text NOT NULL,
    claimed_by bigint,
    claimed_at timestamptz,
    claim_expires_at timestamptz,
    reviewed_by bigint,
    reviewed_at timestamptz,
    review_note text,
    CONSTRAINT pk_merchant_verifications_id PRIMARY KEY (id),
    CONSTRAINT fk_merchant_verifications_merchant FOREIGN KEY (merchant_id)
        REFERENCES public.merchants (id) ON DELETE RESTRICT,
    CONSTRAINT fk_merchant_verifications_claimed_by FOREIGN KEY (claimed_by)
        REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_merchant_verifications_reviewed_by FOREIGN KEY (reviewed_by)
        REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_merchant_verifications_status CHECK (status IN ('pending', 'accepted', 'rejected')),
    CONSTRAINT ck_merchant_verifications_note CHECK (
        char_length(note) <= 1000 AND note ~ '[^[:space:]]'
    ),
    CONSTRAINT ck_merchant_verifications_claim_fields CHECK (
        (claimed_by IS NULL) = (claimed_at IS NULL)
        AND (claimed_by IS NULL) = (claim_expires_at IS NULL)
    ),
    CONSTRAINT ck_merchant_verifications_claim_expiry CHECK (claim_expires_at > claimed_at),
    CONSTRAINT ck_merchant_verifications_review_fields CHECK (
        (reviewed_by IS NULL) = (reviewed_at IS NULL)
        AND (reviewed_by IS NULL) = (review_note IS NULL)
    ),
    CONSTRAINT ck_merchant_verifications_review_note CHECK (
        char_length(review_note) BETWEEN 1 AND 1000 AND review_note !~ '^[[:space:]]|[[:space:]]$'
    ),
    CONSTRAINT ck_merchant_verifications_decision_required CHECK (
        status NOT IN ('accepted', 'rejected') OR reviewed_by IS NOT NULL
    )
);

CREATE UNIQUE INDEX uq_merchant_verifications_pending ON public.merchant_verifications (merchant_id)
WHERE status = 'pending';

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
