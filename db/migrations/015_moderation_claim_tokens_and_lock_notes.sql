-- Existing claims have no client token and must be reacquired.
ALTER TABLE public.reports ADD COLUMN claim_token uuid;
ALTER TABLE public.appeals ADD COLUMN claim_token uuid;
ALTER TABLE public.merchant_verifications ADD COLUMN claim_token uuid;
ALTER TABLE public.reviews ADD COLUMN claim_token uuid;

-- Generate a distinct lease token for each new claim, including claims from SQL clients.
CREATE FUNCTION public.set_moderation_claim_token() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.claimed_by IS NULL THEN
        NEW.claim_token := NULL;
    ELSIF TG_OP = 'INSERT' OR NEW.claim_token IS NULL THEN
        NEW.claim_token := gen_random_uuid();
    ELSIF NEW.claimed_by IS DISTINCT FROM OLD.claimed_by
        OR NEW.claimed_at IS DISTINCT FROM OLD.claimed_at THEN
        NEW.claim_token := gen_random_uuid();
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER reports_claim_token
BEFORE INSERT OR UPDATE OF claimed_by, claimed_at, claim_token ON public.reports
FOR EACH ROW EXECUTE FUNCTION public.set_moderation_claim_token();
CREATE TRIGGER appeals_claim_token
BEFORE INSERT OR UPDATE OF claimed_by, claimed_at, claim_token ON public.appeals
FOR EACH ROW EXECUTE FUNCTION public.set_moderation_claim_token();
CREATE TRIGGER merchant_verifications_claim_token
BEFORE INSERT OR UPDATE OF claimed_by, claimed_at, claim_token ON public.merchant_verifications
FOR EACH ROW EXECUTE FUNCTION public.set_moderation_claim_token();
CREATE TRIGGER reviews_claim_token
BEFORE INSERT OR UPDATE OF claimed_by, claimed_at, claim_token ON public.reviews
FOR EACH ROW EXECUTE FUNCTION public.set_moderation_claim_token();

UPDATE public.reports SET claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE claimed_by IS NOT NULL;
UPDATE public.appeals SET claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE claimed_by IS NOT NULL;
UPDATE public.merchant_verifications SET claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE claimed_by IS NOT NULL;
UPDATE public.reviews SET claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL
WHERE claimed_by IS NOT NULL;

ALTER TABLE public.reports ADD CONSTRAINT ck_reports_claim_token
CHECK ((claimed_by IS NULL) = (claim_token IS NULL));
ALTER TABLE public.appeals ADD CONSTRAINT ck_appeals_claim_token
CHECK ((claimed_by IS NULL) = (claim_token IS NULL));
ALTER TABLE public.merchant_verifications ADD CONSTRAINT ck_merchant_verifications_claim_token
CHECK ((claimed_by IS NULL) = (claim_token IS NULL));
ALTER TABLE public.reviews ADD CONSTRAINT ck_reviews_claim_token
CHECK ((claimed_by IS NULL) = (claim_token IS NULL));

-- Preserve notes alongside audit history even if a business row is removed later.
CREATE TABLE public.identifier_lock_notes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    identifier_id bigint NOT NULL CHECK (identifier_id > 0),
    actor_id bigint NOT NULL CHECK (actor_id > 0),
    request_id text NOT NULL CHECK (request_id <> ''),
    action text NOT NULL CHECK (action IN ('lock', 'unlock')),
    note text NOT NULL CHECK (
        char_length(note) BETWEEN 1 AND 1000 AND note !~ '^[[:space:]]|[[:space:]]$'
    ),
    created_at timestamptz NOT NULL DEFAULT now()
);
REVOKE ALL ON TABLE public.identifier_lock_notes FROM PUBLIC;
CREATE TRIGGER identifier_lock_notes_append_only
BEFORE UPDATE OR DELETE OR TRUNCATE ON public.identifier_lock_notes
FOR EACH STATEMENT EXECUTE FUNCTION public.prevent_audit_log_change();

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
