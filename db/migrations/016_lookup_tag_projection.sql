CREATE OR REPLACE VIEW public.public_lookup_status AS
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
    FROM (
        SELECT DISTINCT attached.tag_id, attached.kind
        FROM public._eligible_reports(identifier.id, identifier.cycle) AS eligible
        CROSS JOIN LATERAL (
            SELECT link.tag_id, link.kind
            FROM public.report_tags AS link
            WHERE link.report_id = eligible.report_id
            -- Keep the lookup bounded by report_id on the report_tags primary key.
            OFFSET 0
        ) AS attached
        WHERE identifier.status = 'HIGH_RISK'
    ) AS attached
    JOIN public.tags AS tag ON (tag.id, tag.kind) = (attached.tag_id, attached.kind)
) AS flag_tags ON true;

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
