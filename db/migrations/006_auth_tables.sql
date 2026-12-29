CREATE TABLE public.otp_codes (
    id bigint GENERATED ALWAYS AS IDENTITY,
    user_id bigint NOT NULL,
    scope text NOT NULL,
    subject_key bytea NOT NULL,
    code_hash bytea NOT NULL,
    attempts integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    closed_at timestamptz,
    closed_reason text,
    CONSTRAINT pk_otp_codes_id PRIMARY KEY (id),
    CONSTRAINT fk_otp_codes_user FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_otp_codes_scope CHECK (scope IN ('registration', 'appeal', 'merchant_phone')),
    CONSTRAINT ck_otp_codes_subject_key CHECK (octet_length(subject_key) > 0),
    CONSTRAINT ck_otp_codes_code_hash CHECK (octet_length(code_hash) > 0),
    CONSTRAINT ck_otp_codes_attempts CHECK (attempts >= 0),
    CONSTRAINT ck_otp_codes_expiry CHECK (expires_at > created_at),
    CONSTRAINT ck_otp_codes_closure CHECK ((closed_at IS NULL) = (closed_reason IS NULL)),
    CONSTRAINT ck_otp_codes_closed_reason CHECK (closed_reason IN ('consumed', 'invalidated', 'expired', 'locked'))
);

-- Elapsed codes still occupy their slot until the service closes them in the same transaction as replacement.
CREATE UNIQUE INDEX uq_otp_codes_open_proof ON public.otp_codes (user_id, scope, subject_key)
WHERE closed_at IS NULL;

CREATE TABLE public.refresh_tokens (
    id bigint GENERATED ALWAYS AS IDENTITY,
    user_id bigint NOT NULL,
    family_id uuid NOT NULL,
    token_hash bytea NOT NULL,
    issued_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    rotated_at timestamptz,
    revoked_at timestamptz,
    replacement_id bigint,
    CONSTRAINT pk_refresh_tokens_id PRIMARY KEY (id),
    CONSTRAINT fk_refresh_tokens_user FOREIGN KEY (user_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_refresh_tokens_replacement FOREIGN KEY (replacement_id)
        REFERENCES public.refresh_tokens (id) ON DELETE RESTRICT,
    CONSTRAINT ck_refresh_tokens_hash CHECK (octet_length(token_hash) > 0),
    CONSTRAINT uq_refresh_tokens_hash UNIQUE (token_hash),
    CONSTRAINT ck_refresh_tokens_expiry CHECK (expires_at > issued_at)
);

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
