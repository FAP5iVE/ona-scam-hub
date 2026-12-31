# 04 · Database specification

Replacement specification authorized 20 Dec 2026. This is a new baseline, not the missing original. Requirements trace to the [task cards](../plan/03-IMPLEMENTATION-PLAN.md), [stack register](../plan/06-STACK-AND-CONSTRAINTS.md) and [decisions](../decisions.md). Concrete storage and sample-data choices not stated there are replacement defaults. [Product rules](03-PRODUCT-RULES.md) control behavior and [the API contract](07-API-CONTRACT.md) controls public shapes.

## 1. Database and migration protocol

PostgreSQL 18 is the CI and deployment target; local PostgreSQL 16 and newer are supported (DX-15). Use raw SQL and the `pgcrypto` and `pg_trgm` extensions only. Number migrations `NNN_snake_case.sql`, starting at `001`, with a positive three-digit version. Apply them in numeric order. Only additive, forward migrations are permitted after deployment. Never edit, delete or rename an applied file.

Migration `001` installs the extensions, creates `public.schema_migrations` with the fields below, and defines `public.set_updated_at()`. Attach the function to tables with an `updated_at` column as a row-level `BEFORE UPDATE` trigger; it sets `NEW.updated_at` to `statement_timestamp()` and returns `NEW`.

| Ledger field | Type and constraint |
| --- | --- |
| `version` | `integer` primary key, greater than zero |
| `filename` | `text NOT NULL UNIQUE`, exact basename |
| `sha256` | `text NOT NULL`, exactly 64 lowercase ASCII hex digits |
| `applied_at` | `timestamptz NOT NULL DEFAULT now()` |

Pass the three psql variables below. `migration_sha256` is SHA-256 of the exact migration file bytes. Keep migration files as LF in Git and in the checkout. The final statement in every migration, including `001`, records only itself:

```sql
INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');
```

The runner supplies `ON_ERROR_STOP=1`, one transaction for the file and its final ledger row, and rejects an incomplete or mismatched ledger. A migration contains no transaction control or psql directives that change runner behavior. A failed file leaves no row or partial DDL. Missing ledger is valid only for an unmigrated database; applied rows must be an ordered prefix of the repository files. Matching applied rows are skipped; a missing applied file, duplicate version, rename or hash mismatch fails. Serialize migration invocations on the same target; never rebuild or drop a remote database. Run SQL checks only against a dedicated disposable database.

Use `bigint GENERATED ALWAYS AS IDENTITY` primary keys except for the migration version, the natural settings and prefix keys, and declared composite keys. Refresh token families use UUIDs; business object identifiers remain bigint. Use `timestamptz` for all instants, UTC for API output and day boundaries, named constraints and indexes (`pk_`, `fk_`, `uq_`, `ck_`, `ix_` plus table and purpose), and an explicit `ON DELETE` on every foreign key. Use text CHECKs for status and type sets. Seed with natural keys, never predefined identity values.

## 2. Repository and database layout

- `db/migrations/`: ordered schema and reference-data migrations, numbered in §7.
- `db/seed/`: small repeatable synthetic development seed, demo subset, and a local-only generated performance seed.
- `db/tests/`: SQL constraints, status, audit and query-count checks; one `PASS:` or `FAIL:` row per assertion. The race test uses two real connections in a scratch database.
- `db/queries/`: parameterized query exercises and query-plan evidence probes. `db/scripts/` holds the PowerShell wrapper; `scripts/dbtool.py` is the cross-platform runner.
- `backend/`, `frontend/`, `contracts/`, `shared/` and `docs/` are sibling directories with separate ownership. Do not write application code into the migration tree.

All v1 relations and helpers use the `public` schema. The migrator owns the schema; the runtime role does not get DDL or ledger write privileges. Only repository paths that serve an authorized workflow may read restricted identifier or contact fields. Public reads use the views in §5 or equally narrow column projections; do not grant anonymous access to database connections or base tables.

## 3. Relations

Columns are `NOT NULL` unless marked nullable. Mutable business rows that include `updated_at` use `set_updated_at()`. Creation timestamps default to `now()`. Use `ON DELETE RESTRICT` for business/history parent rows unless a narrow exception is stated. As a rule, mutable account status is changed in place rather than hard-deleted.

### 3.1 Settings and reference rows (002)

- `app_settings`: `key text` primary key, `value integer`, `description text`, `updated_at timestamptz`. Validate known key ranges in DB-02 (positive except explicitly zeroable). Settings changes are explicit; missing required settings fail rather than falling back to a different number in code.
- `tags`: generated `id`, `kind text` in `scam`, `review`, `code text` (lowercase ASCII snake case, 1–48 chars), `label text` (trimmed nonblank, at most 80), `active boolean DEFAULT true`; both `UNIQUE(kind, code)` and `UNIQUE(id, kind)`.
- `brands`: generated `id`, `name text` (trimmed nonblank, at most 120), `kind text` in `bank`, `telco`, `mobile_money`, `government`, `retailer`, `active boolean DEFAULT true`; unique index on `lower(name)`. Use institutions only.
- `phone_prefixes`: `prefix text` primary key, 1–8 ASCII digits after the country code, `carrier text` nullable, `confidence text` in `verified`, `observed`, `unverified`, `source_note text` nullable. `verified` requires a nonblank carrier and dated source note. Prefer the longest matching prefix as a hint only. Seed published prefixes and confidence as approved in [D-PHONE-01](../decisions/phone-rules.md); do not add an invented carrier or real subscriber number to make a fixture pass.

| Setting | Default | Use |
| --- | ---: | --- |
| `high_risk_reporter_threshold` | 3 | Minimum distinct eligible reporters (product rules) |
| `min_reporter_age_hours` | 24 | Minimum age at submission (task cards) |
| `max_reports_per_reporter_per_day` | 10 | UTC-day submission ceiling; request limiter is separate |
| `anomaly_window_minutes` | 10 | Rolling submission window for burst detection |
| `anomaly_new_account_age_hours` | 72 | Eligible reporter is new if younger than this at submission |
| `anomaly_new_reporter_threshold` | 3 | Distinct new eligible reporters in the window that trigger a hold |
| `otp_ttl_seconds` | 300 | OTP lifetime |
| `otp_max_attempts` | 5 | Incorrect attempts before lock |
| `moderator_claim_minutes` | 15 | Queue claim lifetime (DX-9) |
| `appeal_cooldown_days` | 7 | After appeal rejection, zero allowed only by a changed policy |

Except where marked, the values above are replacement defaults for the synthetic launch. The anomaly policy in §5 is deliberately reversible without a schema change. Apply route limits from the [API contract](07-API-CONTRACT.md#7-token-and-rate-limit-rules) separately; do not count rejected duplicate requests as filed reports. Initial scam tags: `payment_request` (Payment request), `impersonation` (Impersonation), `advance_fee` (Advance fee), `suspicious_link` (Suspicious link), `other` (Other). Initial review tags: `clear_pricing` (Clear pricing), `reliable_delivery` (Reliable delivery), `helpful_service` (Helpful service). Seed one synthetic institution per brand kind, named Example Bank, Example Telecom, Example Mobile Money, Example Public Office and Example Retailer. Public reference lists omit inactive rows; previously saved rows keep their historical tags.

### 3.2 Users (003)

`users`: generated `id`, `role text DEFAULT 'reporter'` in `reporter`, `merchant`, `moderator`, `admin`; `phone_normalized text` nullable, `password_hash text` nullable, `phone_verified_at timestamptz` nullable, `is_active boolean DEFAULT true`, `deleted_at timestamptz` nullable, `created_at` and `updated_at`. For a retained account (`deleted_at IS NULL`), require one canonical phone with `+265` and nine ASCII digits, and a nonblank password hash. Apply D-PHONE-01 allow rules at the application boundary; the DB check covers canonical shape, not prefix assignment. A unique partial index on non-null `phone_normalized` prevents two current accounts with the same phone even when one is deactivated. `phone_verified_at` cannot precede account creation and requires a phone. A soft-deleted account must have `is_active = false` and no phone, password hash or verification timestamp. Preserve role and audit id on retained history. Role changes cannot remove the final active admin; serialize that check in the service transaction (do not rely on a row CHECK for a cross-row invariant).

### 3.3 Identifiers and identifier claims (004)

- `identifiers`: generated `id`, `type text` in `phone`, `email`, `social`, `website`, `normalized_value text` (nonempty, at most 512 chars, restricted), `lookup_key bytea` (exactly 32 bytes, unique), `status text DEFAULT 'UNKNOWN'` in `UNKNOWN`, `PENDING_REVIEW`, `HIGH_RISK`, `UNDER_APPEAL`, `DELISTED`; `cycle integer DEFAULT 1` (positive), `report_count integer DEFAULT 0` (nonnegative distinct eligible count), `anomaly_hold boolean DEFAULT false`, `last_flagged_at timestamptz` nullable, `status_changed_at timestamptz` default `now()`, `locked_by bigint` nullable referencing `users`, `locked_at timestamptz` nullable, and `created_at`, `updated_at`. The two lock fields are both null or both set; the lock means keep HIGH_RISK except while an appeal takes precedence. Raw canonical values and lookup keys must never leave private storage/query projections; see product rules §7 and D4 for matching HMAC input.
- `identifier_claims`: generated `id`, `identifier_id bigint` and `user_id bigint` reference identifiers and users, `status text DEFAULT 'pending'` in `pending`, `verified`, `revoked`, `verified_at timestamptz` nullable, `revoked_at timestamptz` nullable, `created_at`, `updated_at`. Pending requires both timestamps null, verified requires `verified_at` set and `revoked_at` null, revoked requires `revoked_at` set and may retain the earlier verification timestamp. Timestamps follow creation, and revocation cannot precede verification. Partial uniques: `(identifier_id, user_id) WHERE status IN ('pending', 'verified')` and `(identifier_id) WHERE status = 'verified'`. Reopening after revocation makes a new claim. Claim verification is transactional with the proof and cannot replace another active verified owner.

### 3.4 Reports (005)

`reports`: generated `id`; `reporter_id`, `identifier_id` and nullable `brand_id` are foreign keys; positive `cycle`, `channel` per contract §3, nullable `description` at most 1,000 chars, `status` default `open` in `open`, `accepted`, `rejected`, `retracted`, `superseded`; `claimed_by`, `claimed_at`, `claim_expires_at` nullable and all present or all absent; `reviewed_by`, `reviewed_at`, `review_note` nullable and all present or all absent. Claim/reviewer reference users; expiry after claim; note 1–1,000 trimmed chars. `reviewed_by` cannot equal reporter. Accepted and rejected require decision fields; superseded/retracted can retain historical decision fields. Uniqueness is `(identifier_id, cycle, reporter_id) WHERE status IN ('open', 'accepted')`. `report_tags`: composite PK `(report_id, tag_id)`, `kind` constrained to `scam`, `report_id` references reports with `ON DELETE CASCADE`, `(tag_id, kind)` references tags. Report, initial tags and status update commit together. Service enforces at least one tag, ownership exclusion and daily cap under the reporter row lock.

### 3.5 Authentication and proof (006)

`otp_codes`: generated `id`, `user_id`, `scope text` (`registration`, `appeal`, `merchant_phone`), nonempty private `subject_key`, `code_hash`, `attempts integer DEFAULT 0` (nonnegative), `created_at`, `expires_at` after creation, nullable `closed_at` and `closed_reason` (both null or both set; reason `consumed`, `invalidated`, `expired`, `locked`). Only one row for `(user_id, scope, subject_key)` where `closed_at IS NULL`; close elapsed rows before inserting a new code in the same transaction. Do not use a clock function in an index predicate. Bind each proof to a user, subject and scope; avoid storing the clear code.

`refresh_tokens`: generated `id`, `user_id`, `family_id uuid`, `token_hash bytea` nonempty and unique, `issued_at`, `expires_at` after issuance, nullable `rotated_at` and `revoked_at`, nullable `replacement_id` self-reference with `ON DELETE RESTRICT`. Lock the token row and serialize by family for rotation/revocation; only one rotation may succeed and reuse revokes all still-active members. Do not store clear credentials.

### 3.6 Merchants (007)

`merchants`: generated `id`, unique `owner_id` references users, unique lower-case `slug`, `name`, nullable `description` (lengths and reserved slug per contract §6), nullable `identifier_id` references identifiers, nullable `phone_verified_at`, `verification_status` in `unverified`, `verified`, `badge` in `none`, `phone_verified`, `business_verified`, `trusted`; `created_at`, `updated_at`. A partial unique index on `identifier_id` where `phone_verified_at IS NOT NULL` prevents duplicate verified profiles; verification requires an identifier and the owner's active verified claim. `phone_verified` badge requires phone proof; `business_verified` requires business verification and phone proof, and `trusted` builds on both. `merchant_verifications`: generated `id`, `merchant_id` FK, `status` in `pending`, `accepted`, `rejected`, `submitted_at`, private note and nullable claim/decision fields defined like reports. Partial unique per merchant where `pending`. Do not change lookup status from verification.

### 3.7 Appeals (008)

`appeals`: generated `id`, `identifier_id`, `claim_id`, `claimant_id` foreign keys; `prior_status` from the identifier enum excluding `UNDER_APPEAL`; `status` in `open`, `accepted`, `rejected`, `withdrawn`; private `reason` nonblank at most 1,000 chars, `created_at` and nullable claim/decision fields defined like reports. Require claimant to be the verified owner together with the proof transaction. Partial unique on `identifier_id WHERE status = 'open'`. Acceptance atomically clears the lock, supersedes previous counting reports and delists; a later admissible report starts a new cycle. Rejection cooldown measures from the latest rejection decision for the identifier.

### 3.8 Reviews (009)

`reviews`: generated `id`, `merchant_id`, `reviewer_id` foreign keys, `rating integer` 1–5, optional private `comment` at most 280 chars, `comment_status` in `none`, `pending`, `accepted`, `rejected`, `published boolean DEFAULT true`, plus timestamps and claim/decision columns for pending comments. No comment means `none`; unapproved text is not read publicly. Unique `(merchant_id, reviewer_id)`. Enforce no self-review in the same transaction as review creation. `review_tags`: composite PK `(review_id, tag_id)`, `kind` constrained to `review`, composite FK to `tags` and cascaded deletion from a review. `review_replies`: PK `review_id` (FK to review), `merchant_id` FK, nonblank `text` up to 280 chars, `created_at`; enforce reply ownership across the two rows transactionally. Require one review tag per review transaction. Keep a numeric `trusted` badge off until its policy is approved; do not invent a hidden threshold.

### 3.9 Audit (010)

`audit_log`: generated `id`, nullable `actor_id bigint` (historical id, not a cascading FK), nullable `request_id text`, `action text` (`insert`, `update`, `delete` for row triggers), `target_type text`, `target_id bigint`, `occurred_at timestamptz DEFAULT now()`. Record only IDs and safe metadata, never whole rows, proof material, private notes or PII. A generic `AFTER INSERT OR UPDATE OR DELETE` row trigger audits `users`, `identifiers`, `identifier_claims`, `reports`, `merchants`, `merchant_verifications`, `appeals`, `reviews` and `evidence_files`. Because `evidence_files` arrives in 011, attach its trigger in 011 after creating the table. For any other audited row with a nonstandard id, add a deliberate target mapping rather than logging arbitrary data. Generic trigger reads `nullif(current_setting('app.actor_id', true), '')` and similarly for `app.request_id`; the backend sets them with `set_config(..., true)`. Missing settings are NULL. History inserts commit with the originating transaction; reject UPDATE, DELETE and runtime TRUNCATE on the audit log. Audit inserts are allowed to the trigger owner, not direct runtime clients.

### 3.9a Moderation claim generations and private lock history (015; CR-003)

All four queue tables add a nullable UUIDv4 claim generation token. It is present exactly when the other claim columns are present. Each acquisition rotates the token; release, decision and any terminal transition clear it with the claim columns. Require the matching generation before a decision or release. Expire abandoned claims safely.

Identifier lock/unlock history retains the identifier ID, staff actor ID, action (lock/unlock), nonblank private note of at most 1,000 characters, request ID and timestamp. The event and associated identifier change commit together. History is append-only, accessible only to authorized private storage paths. Public audit events retain only IDs and metadata.

### 3.10 Evidence and rate limits (011)

`evidence_files`: generated `id`, `report_id` FK, uploader FK, opaque storage key (unique), `mime_type`, `size_bytes bigint` in `1..5242880`, `created_at`; allowed MIME types for future approval are `application/pdf`, `image/jpeg`, `image/png` and `image/webp`. No user filenames or object URLs in public output. The table can exist while upload and download remain disabled under the product and API rules.

`rate_limit_counters`: composite PK `(group_key, subject_key, window_start)`, `window_start timestamptz`, `count bigint` positive. Keys encode opaque rate subjects, not raw identifiers. Increment atomically with `INSERT ... ON CONFLICT ... DO UPDATE`; calculate retry timing from the same fixed window. Expire counters after lookback is no longer needed. Time values and ceilings come from the contract and the decision table, not hard-coded into the schema.

## 4. Integrity across rows

Use composite tag foreign keys even if the service checks type. Use an explicit lock for checks that depend on multiple rows (unique owner proof, account deletion/role changes, daily cap, status recomputation). Lock the parent identifier before report/status changes; acquire cross-entity locks in a consistent order. A queue claim uses `FOR UPDATE SKIP LOCKED` and an `UPDATE ... RETURNING` within the transaction. Expired claims can be replaced; an old claimant may not decide a newly claimed row. Test real races, not just sequential duplicate inserts.

## 5. Functions and read projections

- `independent_reporter_count(identifier_id bigint)` returns the distinct eligible active-cycle count. Count only `open` and `accepted`, and enforce §5 of the product rules. Use the report timestamp for account age and current account state for active/verified checks. Exclude currently verified owners.
- `anomaly_hold_applies(identifier_id bigint)` checks active-cycle reports within the rolling `anomaly_window_minutes`. Hold when at least `anomaly_new_reporter_threshold` distinct eligible reporters were younger than `anomaly_new_account_age_hours` at their submission. An active hold expires when the threshold is no longer met; a periodic recompute or a subsequent write must remove it before displaying stored state as current.
- `recompute_identifier_status(identifier_id bigint)` locks the identifier and atomically updates distinct count, hold flag, status and transition timestamps. Apply precedence from the product rules: open appeal, delisting or cycle reset, staff lock, then ordinary count and hold. A delisted row does not become pending without an admissible new report. On a transition into HIGH_RISK set `last_flagged_at` to the transition time. Keep the timestamp internal if the row leaves HIGH_RISK.
- `mask_identifier(type text, normalized_value text)` applies product rules §7; never sends raw values or keys to a client.

The four views are `public_lookup_status` (internal identifier ID for narrow lookup joins, public status and status-gated database fields), `public_recent_flags` (HIGH_RISK only, masked identifier, type, count, tags and time), `public_merchant_profiles` (public name, slug, description, badge and associated public status), and `public_published_reviews` (merchant id for joins, review id, rating, review tags, permitted text/reply and creation time). No `normalized_value`, `lookup_key`, private proof data, reviewer ID, non-public decision text, or unmasked phone appears in their projections. The public API excludes internal join IDs not listed in the contract and applies strict schemas and branch-specific omission for any non-HIGH_RISK metadata.

## 6. Performance indexes (014)

The identifier key's unique index already handles exact lookups; do not add a duplicate. Add a HIGH_RISK feed keyset index `(last_flagged_at DESC, id DESC)` restricted to HIGH_RISK; active reports `(identifier_id, cycle, created_at DESC, id DESC)` restricted to `open` and `accepted`; personal history `(reporter_id, created_at DESC, id DESC)`; open report queue `(created_at ASC, id ASC)` restricted to `open`, with claim expiry checked at query time; published reviews `(merchant_id, created_at DESC, id DESC)` restricted to published rows; and internal demo similarity GIN on `normalized_value gin_trgm_ops` restricted to website identifiers. The similarity query is not a public API and is never used to declare an exact match. Document the query each index serves and before/after `EXPLAIN (ANALYZE, BUFFERS)` results from the local performance seed.

## 7. Migration sequence

| Version | Filename |
| --- | --- |
| 001 | `001_extensions_and_helpers.sql` |
| 002 | `002_settings_reference.sql` |
| 003 | `003_users.sql` |
| 004 | `004_identifiers_claims.sql` |
| 005 | `005_reports.sql` |
| 006 | `006_auth_tables.sql` |
| 007 | `007_merchants.sql` |
| 008 | `008_appeals.sql` |
| 009 | `009_reviews.sql` |
| 010 | `010_audit.sql` |
| 011 | `011_evidence_rate_limit.sql` |
| 012 | `012_status_functions.sql` |
| 013 | `013_views.sql` |
| 014 | `014_performance_indexes.sql` |
| 015 | `015_moderation_claim_tokens_and_lock_notes.sql` |

## 8. Query exercises and vocabulary

Use the vocabulary in [work structure §8](../plan/04-WORK-STRUCTURE.md#8-glossary-use-these-words-nowhere-else-invent-new-ones). Replacement query set: A1 reports with identifiers; A2 reports with tags; A3 tag counts by kind; A4 reporter received counts (including zeros, internal); A5 counts by active cycle; A6 brands and linked reports; A7 verified claims; A8 pending reviews by merchant; A9 published rating summary; A10 appeals by status. B1 latest report per identifier, breaking timestamp ties by ID; B2 ordered report timeline with previous report (NULL for first); B3 UTC daily counts; B4 eligible counts by cycle; B5 claim next open report with `SKIP LOCKED` and `UPDATE ... RETURNING`; B6 masked HIGH_RISK keyset page. C1 exact key lookup; C2 recent flag page; C3 open claim batch; C4 internal website trigram look-alikes. Document purpose and fixture-derived exact counts above each query and verify counts from fixtures, not the query itself.

## 9. Status scenario coverage

Cover no active reports (`UNKNOWN`); one/two eligible reports (`PENDING_REVIEW`); three/four independent eligible reporters (`HIGH_RISK` unless held); duplicate active report refusal; repeat reporter counts once; reject or retract the decisive report and drop below threshold; a burst held pending; own identifier rejected; an under-age account can file but does not count; UTC daily cap; accepted appeal then a later fresh cycle; rejected appeal returns the previous derived state; an open appeal overrides a staff lock. Assert both public shape and state, and vary a setting in the fixture to prove the threshold is read from the database.

## 10. Seeds and isolation

Use roughly 200 synthetic rows, 30 fictional users including four staff and six merchants, reports of multiple ages and statuses, and the cases in §9. Make seed reruns repeatable using natural keys. Keep the demo subset small. Use `example.test`, the fixture-policy-approved phone namespace and offline test OTP only. Compute the identifier key in SQL with `pgcrypto` from the psql-provided key and `convert_to(type || ':' || normalized_value, 'UTF8')`; parity tests compare against the backend bytes. Never persist the key, print it, or use real contact details. Property or bulk generation stays in an isolated local database; never run the million-row performance seed in CI, tests or on Neon.

## 11. ERD

`scripts/erd.py` generates [the Mermaid ERD](../erd/erd-v1.md) from an applied schema, including every base table and every FK with the direction and deletion rule. Do not expose rows or credentials in the diagram or checked-in evidence.
