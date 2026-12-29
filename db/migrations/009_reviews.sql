CREATE TABLE public.reviews (
    id bigint GENERATED ALWAYS AS IDENTITY,
    merchant_id bigint NOT NULL,
    reviewer_id bigint NOT NULL,
    rating integer NOT NULL,
    comment text,
    comment_status text NOT NULL DEFAULT 'none',
    published boolean NOT NULL DEFAULT true,
    claimed_by bigint,
    claimed_at timestamptz,
    claim_expires_at timestamptz,
    reviewed_by bigint,
    reviewed_at timestamptz,
    review_note text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_reviews_id PRIMARY KEY (id),
    CONSTRAINT fk_reviews_merchant FOREIGN KEY (merchant_id) REFERENCES public.merchants (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reviews_reviewer FOREIGN KEY (reviewer_id) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reviews_claimed_by FOREIGN KEY (claimed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_reviews_reviewed_by FOREIGN KEY (reviewed_by) REFERENCES public.users (id) ON DELETE RESTRICT,
    CONSTRAINT uq_reviews_merchant_reviewer UNIQUE (merchant_id, reviewer_id),
    CONSTRAINT ck_reviews_rating CHECK (rating BETWEEN 1 AND 5),
    CONSTRAINT ck_reviews_comment CHECK (char_length(comment) <= 280),
    CONSTRAINT ck_reviews_comment_status CHECK (comment_status IN ('none', 'pending', 'accepted', 'rejected')),
    CONSTRAINT ck_reviews_comment_presence CHECK ((comment IS NULL) = (comment_status = 'none')),
    CONSTRAINT ck_reviews_claim_fields CHECK (
        (claimed_by IS NULL) = (claimed_at IS NULL)
        AND (claimed_by IS NULL) = (claim_expires_at IS NULL)
    ),
    CONSTRAINT ck_reviews_claim_expiry CHECK (claim_expires_at > claimed_at),
    CONSTRAINT ck_reviews_claim_pending CHECK (claimed_by IS NULL OR comment_status = 'pending'),
    CONSTRAINT ck_reviews_review_fields CHECK (
        (reviewed_by IS NULL) = (reviewed_at IS NULL)
        AND (reviewed_by IS NULL) = (review_note IS NULL)
    ),
    CONSTRAINT ck_reviews_review_note CHECK (
        char_length(review_note) BETWEEN 1 AND 1000 AND review_note !~ '^[[:space:]]|[[:space:]]$'
    ),
    CONSTRAINT ck_reviews_review_not_self CHECK (reviewed_by <> reviewer_id),
    CONSTRAINT ck_reviews_decision_state CHECK (
        (comment_status IN ('accepted', 'rejected') AND reviewed_by IS NOT NULL)
        OR (comment_status IN ('none', 'pending') AND reviewed_by IS NULL)
    )
);

CREATE TRIGGER reviews_set_updated_at
BEFORE UPDATE ON public.reviews
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.review_tags (
    review_id bigint NOT NULL,
    tag_id bigint NOT NULL,
    kind text NOT NULL DEFAULT 'review',
    CONSTRAINT pk_review_tags PRIMARY KEY (review_id, tag_id),
    CONSTRAINT fk_review_tags_review FOREIGN KEY (review_id) REFERENCES public.reviews (id) ON DELETE CASCADE,
    CONSTRAINT fk_review_tags_tag_kind FOREIGN KEY (tag_id, kind) REFERENCES public.tags (id, kind) ON DELETE RESTRICT,
    CONSTRAINT ck_review_tags_kind CHECK (kind = 'review')
);

CREATE TABLE public.review_replies (
    review_id bigint NOT NULL,
    merchant_id bigint NOT NULL,
    text text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_review_replies_review PRIMARY KEY (review_id),
    CONSTRAINT fk_review_replies_review FOREIGN KEY (review_id) REFERENCES public.reviews (id) ON DELETE RESTRICT,
    CONSTRAINT fk_review_replies_merchant FOREIGN KEY (merchant_id)
        REFERENCES public.merchants (id) ON DELETE RESTRICT,
    CONSTRAINT ck_review_replies_text CHECK (char_length(text) <= 280 AND text ~ '[^[:space:]]')
);

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
