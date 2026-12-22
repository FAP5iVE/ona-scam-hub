CREATE TABLE public.identifiers (
    id bigint GENERATED ALWAYS AS IDENTITY,
    type text NOT NULL,
    normalized_value text NOT NULL,
    lookup_key bytea NOT NULL,
    status text NOT NULL DEFAULT 'UNKNOWN',
    cycle integer NOT NULL DEFAULT 1,
    report_count integer NOT NULL DEFAULT 0,
    anomaly_hold boolean NOT NULL DEFAULT false,
    last_flagged_at timestamptz,
    status_changed_at timestamptz NOT NULL DEFAULT now(),
    locked_by bigint,
    locked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_identifiers_id PRIMARY KEY (id),
    CONSTRAINT ck_identifiers_type CHECK (type IN ('phone', 'email', 'social', 'website')),
    CONSTRAINT ck_identifiers_normalized_value CHECK (char_length(normalized_value) BETWEEN 1 AND 512),
    CONSTRAINT ck_identifiers_lookup_key CHECK (octet_length(lookup_key) = 32),
    CONSTRAINT uq_identifiers_lookup_key UNIQUE (lookup_key),
    CONSTRAINT ck_identifiers_status CHECK (
        status IN ('UNKNOWN', 'PENDING_REVIEW', 'HIGH_RISK', 'UNDER_APPEAL', 'DELISTED')
    ),
    CONSTRAINT ck_identifiers_cycle CHECK (cycle > 0),
    CONSTRAINT ck_identifiers_report_count CHECK (report_count >= 0),
    CONSTRAINT fk_identifiers_locked_by FOREIGN KEY (locked_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_identifiers_lock CHECK ((locked_by IS NULL) = (locked_at IS NULL))
);

CREATE TRIGGER identifiers_set_updated_at
BEFORE UPDATE ON public.identifiers
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.identifier_claims (
    id bigint GENERATED ALWAYS AS IDENTITY,
    identifier_id bigint NOT NULL,
    user_id bigint NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    verified_at timestamptz,
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_identifier_claims_id PRIMARY KEY (id),
    CONSTRAINT fk_identifier_claims_identifier FOREIGN KEY (identifier_id)
        REFERENCES public.identifiers (id) ON DELETE RESTRICT,
    CONSTRAINT fk_identifier_claims_user FOREIGN KEY (user_id)
        REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_identifier_claims_status CHECK (status IN ('pending', 'verified', 'revoked')),
    CONSTRAINT ck_identifier_claims_timestamps CHECK (
        (status = 'pending' AND verified_at IS NULL AND revoked_at IS NULL)
        OR (status = 'verified' AND verified_at IS NOT NULL AND revoked_at IS NULL)
        OR (status = 'revoked' AND revoked_at IS NOT NULL)
    ),
    CONSTRAINT ck_identifier_claims_chronology CHECK (
        (verified_at IS NULL OR verified_at >= created_at)
        AND (revoked_at IS NULL OR revoked_at >= created_at)
        AND (verified_at IS NULL OR revoked_at IS NULL OR revoked_at >= verified_at)
    )
);

CREATE UNIQUE INDEX uq_identifier_claims_active ON public.identifier_claims (identifier_id, user_id)
WHERE status IN ('pending', 'verified');

CREATE UNIQUE INDEX uq_identifier_claims_verified ON public.identifier_claims (identifier_id)
WHERE status = 'verified';

CREATE TRIGGER identifier_claims_set_updated_at
BEFORE UPDATE ON public.identifier_claims
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
