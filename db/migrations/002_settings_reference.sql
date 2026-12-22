CREATE TABLE public.app_settings (
    key text,
    value integer NOT NULL,
    description text NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_app_settings_key PRIMARY KEY (key),
    CONSTRAINT ck_app_settings_value CHECK (value > 0)
);

CREATE TRIGGER app_settings_set_updated_at
BEFORE UPDATE ON public.app_settings
FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

CREATE TABLE public.tags (
    id bigint GENERATED ALWAYS AS IDENTITY,
    kind text NOT NULL,
    code text NOT NULL,
    label text NOT NULL,
    active boolean NOT NULL DEFAULT true,
    CONSTRAINT pk_tags_id PRIMARY KEY (id),
    CONSTRAINT uq_tags_kind_code UNIQUE (kind, code),
    CONSTRAINT uq_tags_id_kind UNIQUE (id, kind),
    CONSTRAINT ck_tags_kind CHECK (kind IN ('scam', 'review')),
    CONSTRAINT ck_tags_code CHECK (
        char_length(code) BETWEEN 1 AND 48 AND code COLLATE "C" ~ '^[a-z][a-z0-9]*(_[a-z0-9]+)*$'
    ),
    CONSTRAINT ck_tags_label CHECK (
        char_length(label) BETWEEN 1 AND 80 AND label !~ '^[[:space:]]|[[:space:]]$'
    )
);

CREATE TABLE public.brands (
    id bigint GENERATED ALWAYS AS IDENTITY,
    name text NOT NULL,
    kind text NOT NULL,
    active boolean NOT NULL DEFAULT true,
    CONSTRAINT pk_brands_id PRIMARY KEY (id),
    CONSTRAINT ck_brands_kind CHECK (kind IN ('bank', 'telco', 'mobile_money', 'government', 'retailer')),
    CONSTRAINT ck_brands_name CHECK (
        char_length(name) BETWEEN 1 AND 120 AND name !~ '^[[:space:]]|[[:space:]]$'
    )
);

CREATE UNIQUE INDEX uq_brands_lower_name ON public.brands (lower(name));

CREATE TABLE public.phone_prefixes (
    prefix text,
    carrier text,
    confidence text NOT NULL,
    source_note text,
    CONSTRAINT pk_phone_prefixes_prefix PRIMARY KEY (prefix),
    CONSTRAINT ck_phone_prefixes_prefix CHECK (prefix COLLATE "C" ~ '^[0-9]{1,8}$'),
    CONSTRAINT ck_phone_prefixes_confidence CHECK (confidence IN ('verified', 'observed', 'unverified')),
    CONSTRAINT ck_phone_prefixes_verified CHECK (
        confidence <> 'verified' OR (
            carrier IS NOT NULL AND carrier ~ '[^[:space:]]'
            AND source_note IS NOT NULL AND source_note ~ '[[:alpha:]]'
            AND source_note COLLATE "C" ~ '(^|[^0-9])[0-9]{4}([^0-9]|$)'
        )
    )
);

INSERT INTO public.app_settings (key, value, description) VALUES
    ('high_risk_reporter_threshold', 3, 'Independent reporters needed for HIGH_RISK'),
    ('min_reporter_age_hours', 24, 'Minimum account age in hours at submission for a report to count'),
    ('max_reports_per_reporter_per_day', 10, 'Maximum reports submitted per reporter per UTC day'),
    ('anomaly_window_minutes', 10, 'Rolling window in minutes for a burst of reports'),
    ('anomaly_new_account_age_hours', 72, 'Account age in hours below which a reporter is new'),
    ('anomaly_new_reporter_threshold', 3, 'Distinct new independent reporters needed for an anomaly hold'),
    ('otp_ttl_seconds', 300, 'OTP lifetime in seconds'),
    ('otp_max_attempts', 5, 'Incorrect OTP attempts before lockout'),
    ('moderator_claim_minutes', 15, 'Minutes before a moderation claim expires'),
    ('appeal_cooldown_days', 7, 'Days before another appeal after rejection');

INSERT INTO public.tags (kind, code, label) VALUES
    ('scam', 'payment_request', 'Payment request'),
    ('scam', 'impersonation', 'Impersonation'),
    ('scam', 'advance_fee', 'Advance fee'),
    ('scam', 'suspicious_link', 'Suspicious link'),
    ('scam', 'other', 'Other'),
    ('review', 'clear_pricing', 'Clear pricing'),
    ('review', 'reliable_delivery', 'Reliable delivery'),
    ('review', 'helpful_service', 'Helpful service');

INSERT INTO public.brands (kind, name) VALUES
    ('bank', 'Example Bank'),
    ('telco', 'Example Telecom'),
    ('mobile_money', 'Example Mobile Money'),
    ('government', 'Example Public Office'),
    ('retailer', 'Example Retailer');

-- The published ranges do not establish current carrier ownership.
INSERT INTO public.phone_prefixes (prefix, confidence, source_note)
SELECT prefix, 'observed',
    'MACRA Malawi National Numbering Plan (2021), section 4.3, Table 3. https://macra.mw/download/28/numbering/250971/numbering-plan-revised.pdf#page=4'
FROM (VALUES ('88'), ('99')) AS ranges(prefix);

INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
