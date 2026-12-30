CREATE VIEW public.public_lookup_status AS
SELECT identifier.id AS identifier_id,
    CASE WHEN identifier.status = 'DELISTED' THEN 'UNKNOWN' ELSE identifier.status END AS status,
    CASE WHEN identifier.status = 'HIGH_RISK' THEN identifier.report_count END AS report_count,
    CASE WHEN identifier.status = 'HIGH_RISK' THEN COALESCE(flag_tags.tags, '[]'::jsonb) END AS tags,
    CASE WHEN identifier.status = 'HIGH_RISK' THEN identifier.last_flagged_at END AS last_flagged_at
FROM public.identifiers AS identifier
LEFT JOIN LATERAL (
    SELECT jsonb_agg(
        jsonb_build_object('id', tag.id::text, 'kind', tag.kind, 'code', tag.code, 'label', tag.label)
        ORDER BY tag.label, tag.id
    ) AS tags
    FROM public.tags AS tag
    WHERE identifier.status = 'HIGH_RISK'
        AND EXISTS (
            SELECT 1 FROM public._eligible_reports(identifier.id, identifier.cycle) AS eligible
            JOIN public.report_tags AS attached ON attached.report_id = eligible.report_id
            WHERE (attached.tag_id, attached.kind) = (tag.id, tag.kind)
        )
) AS flag_tags ON true;

CREATE VIEW public.public_recent_flags AS
SELECT identifier.id AS identifier_id,
    public.mask_identifier(identifier.type, identifier.normalized_value) AS masked_identifier,
    identifier.type,
    identifier.status,
    identifier.report_count,
    projection.tags,
    identifier.last_flagged_at
FROM public.identifiers AS identifier
JOIN public.public_lookup_status AS projection ON projection.identifier_id = identifier.id
WHERE identifier.status = 'HIGH_RISK';

CREATE VIEW public.public_merchant_profiles AS
SELECT merchant.slug, merchant.name, merchant.description, merchant.badge,
    projection.status AS phone_status
FROM public.merchants AS merchant
LEFT JOIN public.public_lookup_status AS projection ON projection.identifier_id = merchant.identifier_id
    AND merchant.phone_verified_at IS NOT NULL;

CREATE VIEW public.public_published_reviews AS
SELECT review.merchant_id, review.id, review.rating,
    COALESCE(review_tags.tags, '[]'::jsonb) AS tags,
    CASE WHEN review.comment_status = 'accepted' THEN review.comment END AS comment,
    reply.text AS reply, review.created_at
FROM public.reviews AS review
LEFT JOIN public.review_replies AS reply ON reply.review_id = review.id
LEFT JOIN LATERAL (
    SELECT jsonb_agg(
        jsonb_build_object('id', tag.id::text, 'kind', tag.kind, 'code', tag.code, 'label', tag.label)
        ORDER BY tag.label, tag.id
    ) AS tags
    FROM public.review_tags AS attached
    JOIN public.tags AS tag ON (tag.id, tag.kind) = (attached.tag_id, attached.kind)
    WHERE attached.review_id = review.id
) AS review_tags ON true
WHERE review.published;

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
