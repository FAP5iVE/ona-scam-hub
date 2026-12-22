CREATE TABLE public.users (
    id bigint GENERATED ALWAYS AS IDENTITY,
    role text NOT NULL DEFAULT 'reporter',
    phone_normalized text,
    password_hash text,
    phone_verified_at timestamptz,
    is_active boolean NOT NULL DEFAULT true,
    deleted_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_users_id PRIMARY KEY (id),
    CONSTRAINT ck_users_role CHECK (role IN ('reporter', 'merchant', 'moderator', 'admin')),
    CONSTRAINT ck_users_phone CHECK (phone_normalized COLLATE "C" ~ '^[+]265[0-9]{9}$'),
    CONSTRAINT ck_users_phone_verified CHECK (
        phone_verified_at IS NULL OR (phone_normalized IS NOT NULL AND phone_verified_at >= created_at)
    ),
    CONSTRAINT ck_users_retained CHECK (
        deleted_at IS NOT NULL OR (
            phone_normalized IS NOT NULL AND password_hash IS NOT NULL AND password_hash ~ '[^[:space:]]'
        )
    ),
    CONSTRAINT ck_users_deleted CHECK (
        deleted_at IS NULL OR (
            NOT is_active AND phone_normalized IS NULL AND password_hash IS NULL AND phone_verified_at IS NULL
        )
    )
);

CREATE UNIQUE INDEX uq_users_phone_normalized ON public.users (phone_normalized)
WHERE phone_normalized IS NOT NULL;

CREATE TRIGGER users_set_updated_at
BEFORE UPDATE ON public.users
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
