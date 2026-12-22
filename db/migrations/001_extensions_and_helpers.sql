CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public;

CREATE TABLE public.schema_migrations (
    version integer,
    filename text NOT NULL,
    sha256 text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_schema_migrations_version PRIMARY KEY (version),
    CONSTRAINT ck_schema_migrations_version CHECK (version > 0),
    CONSTRAINT uq_schema_migrations_filename UNIQUE (filename),
    CONSTRAINT ck_schema_migrations_sha256 CHECK (sha256 COLLATE "C" ~ '^[0-9a-f]{64}$')
);

CREATE FUNCTION public.set_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
