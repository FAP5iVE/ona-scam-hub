CREATE TABLE public.evidence_files (
    id bigint GENERATED ALWAYS AS IDENTITY,
    report_id bigint NOT NULL,
    uploader_id bigint NOT NULL,
    storage_key text NOT NULL,
    mime_type text NOT NULL,
    size_bytes bigint NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_evidence_files_id PRIMARY KEY (id),
    CONSTRAINT fk_evidence_files_report FOREIGN KEY (report_id) REFERENCES public.reports (id) ON DELETE RESTRICT,
    CONSTRAINT fk_evidence_files_uploader FOREIGN KEY (uploader_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT uq_evidence_files_storage_key UNIQUE (storage_key),
    CONSTRAINT ck_evidence_files_storage_key CHECK (storage_key ~ '[^[:space:]]'),
    CONSTRAINT ck_evidence_files_mime_type CHECK (mime_type IN ('application/pdf', 'image/jpeg', 'image/png', 'image/webp')),
    CONSTRAINT ck_evidence_files_size CHECK (size_bytes BETWEEN 1 AND 5242880)
);

CREATE TABLE public.rate_limit_counters (
    group_key text NOT NULL,
    subject_key bytea NOT NULL,
    window_start timestamptz NOT NULL,
    count bigint NOT NULL,
    CONSTRAINT pk_rate_limit_counters PRIMARY KEY (group_key, subject_key, window_start),
    CONSTRAINT ck_rate_limit_counters_group_key CHECK (group_key ~ '[^[:space:]]'),
    CONSTRAINT ck_rate_limit_counters_subject_key CHECK (octet_length(subject_key) > 0),
    CONSTRAINT ck_rate_limit_counters_count CHECK (count > 0)
);

CREATE TRIGGER evidence_files_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.evidence_files
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
