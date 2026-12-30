-- A1: Reports with their identifier type. Expected: 41 rows.
CREATE TEMP VIEW a1_reports_with_identifiers AS
SELECT report.id, report.identifier_id, identifier.type, report.status
FROM public.reports AS report
JOIN public.identifiers AS identifier ON identifier.id = report.identifier_id;

-- A2: Tags attached to reports. Expected: 41 rows.
CREATE TEMP VIEW a2_reports_with_tags AS
SELECT report.id AS report_id, tag.code, tag.label
FROM public.reports AS report
JOIN public.report_tags AS link ON link.report_id = report.id
JOIN public.tags AS tag ON (tag.id, tag.kind) = (link.tag_id, link.kind);

-- A3: Tag assignments by kind, including kinds with no assignments. Expected: 2 rows.
CREATE TEMP VIEW a3_tag_counts AS
SELECT tag.kind, count(report_tag.report_id) + count(review_tag.review_id) AS assignments
FROM public.tags AS tag
LEFT JOIN public.report_tags AS report_tag ON (report_tag.tag_id, report_tag.kind) = (tag.id, tag.kind)
LEFT JOIN public.review_tags AS review_tag ON (review_tag.tag_id, review_tag.kind) = (tag.id, tag.kind)
GROUP BY tag.kind;

-- A4: Reports received from every account, including accounts with zero. Expected: 30 rows.
CREATE TEMP VIEW a4_reports_per_account AS
SELECT account.id AS reporter_id, count(report.id) AS received
FROM public.users AS account
LEFT JOIN public.reports AS report ON report.reporter_id = account.id
GROUP BY account.id;

-- A5: Open and accepted reports in each identifier's active cycle. Expected: 37 rows.
CREATE TEMP VIEW a5_active_cycle_counts AS
SELECT identifier.id AS identifier_id, identifier.cycle, count(report.id) AS counting_reports
FROM public.identifiers AS identifier
LEFT JOIN public.reports AS report ON report.identifier_id = identifier.id AND report.cycle = identifier.cycle
    AND report.status IN ('open', 'accepted')
GROUP BY identifier.id, identifier.cycle;

-- A6: Brand links, including unreferenced brands. Expected: 5 rows.
CREATE TEMP VIEW a6_brand_report_counts AS
SELECT brand.id, brand.name, count(report.id) AS linked_reports
FROM public.brands AS brand
LEFT JOIN public.reports AS report ON report.brand_id = brand.id
GROUP BY brand.id, brand.name;

-- A7: Verified identifier claims for internal inspection. Expected: 6 rows.
CREATE TEMP VIEW a7_verified_claims AS
SELECT claim.id, claim.identifier_id, claim.user_id, claim.verified_at
FROM public.identifier_claims AS claim
WHERE claim.status = 'verified';

-- A8: Merchant queue counts for reviews with a pending comment. Expected: 6 rows.
CREATE TEMP VIEW a8_pending_reviews AS
SELECT merchant.id AS merchant_id, count(review.id) AS pending_reviews
FROM public.merchants AS merchant
LEFT JOIN public.reviews AS review ON review.merchant_id = merchant.id AND review.comment_status = 'pending'
GROUP BY merchant.id;

-- A9: Counts and mean rating of published reviews by merchant. Expected: 6 rows.
CREATE TEMP VIEW a9_published_ratings AS
SELECT merchant.id AS merchant_id, count(review.id) AS reviews, avg(review.rating) AS mean_rating
FROM public.merchants AS merchant
LEFT JOIN public.reviews AS review ON review.merchant_id = merchant.id AND review.published
GROUP BY merchant.id;

-- A10: Appeals grouped by statuses that occur in the fixture. Expected: 3 rows.
CREATE TEMP VIEW a10_appeal_counts AS
SELECT appeal.status, count(*) AS appeals
FROM public.appeals AS appeal
GROUP BY appeal.status;
