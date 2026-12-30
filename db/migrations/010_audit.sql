CREATE TABLE public.audit_log (
    id bigint GENERATED ALWAYS AS IDENTITY,
    actor_id bigint,
    request_id text,
    action text NOT NULL,
    target_type text NOT NULL,
    target_id bigint NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_audit_log_id PRIMARY KEY (id),
    CONSTRAINT ck_audit_log_action CHECK (action IN ('insert', 'update', 'delete'))
);

REVOKE ALL ON TABLE public.audit_log FROM PUBLIC;

CREATE FUNCTION public.prevent_audit_log_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION USING ERRCODE = '55000', MESSAGE = 'Audit history is append-only.';
END;
$$;

CREATE TRIGGER audit_log_append_only
BEFORE UPDATE OR DELETE OR TRUNCATE ON public.audit_log
FOR EACH STATEMENT EXECUTE FUNCTION public.prevent_audit_log_change();

-- The application needs write access to business rows without insert access to audit history.
CREATE FUNCTION public.audit_row_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    INSERT INTO public.audit_log (actor_id, request_id, action, target_type, target_id)
    VALUES (
        nullif(current_setting('app.actor_id', true), '')::bigint,
        nullif(current_setting('app.request_id', true), ''),
        lower(TG_OP), TG_TABLE_NAME,
        CASE WHEN TG_OP = 'DELETE' THEN OLD.id ELSE NEW.id END
    );
    RETURN NULL;
END;
$$;

REVOKE ALL ON FUNCTION public.audit_row_change() FROM PUBLIC;

CREATE TRIGGER users_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.users
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER identifiers_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.identifiers
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER identifier_claims_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.identifier_claims
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER reports_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.reports
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER merchants_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.merchants
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER merchant_verifications_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.merchant_verifications
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER appeals_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.appeals
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

CREATE TRIGGER reviews_audit_row_change
AFTER INSERT OR UPDATE OR DELETE ON public.reviews
FOR EACH ROW EXECUTE FUNCTION public.audit_row_change();

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
