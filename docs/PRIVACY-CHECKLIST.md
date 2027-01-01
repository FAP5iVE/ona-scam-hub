# Privacy checklist and data inventory

QA-13 · 1 Jan 2027. The inventory covers the synthetic application through migration 015. Real-data use requires an owner decision after Malawian legal review. The existence of a column, workflow or draft notice does not establish a lawful purpose, retention period or right to disclose it.

## Database inventory

All base tables below live in the PostgreSQL `public` schema. The schema name does not grant visitors database access. “Reads” identifies the application principals and projections permitted by code. Authorized database operators may have broader access through database privileges. Verify effective operator, runtime and migrator grants for the intended deployment before considering real data. Default technical lifetimes below describe validity or eligibility. They do not set approval for record retention.

| Table | Columns | Purpose | Reads | Retention and deletion |
| --- | --- | --- | --- | --- |
| `app_settings` | `key`, `value`, `description`, `updated_at` | Configure policy and expiry limits. | Runtime policy readers and database operators. | Retained as configuration. Update through the policy process. No row-expiry rule. |
| `appeals` | `id`, `identifier_id`, `claim_id`, `claimant_id`, `prior_status`, `status`, `reason`, `claimed_by`, `claimed_at`, `claim_expires_at`, `reviewed_by`, `reviewed_at`, `review_note`, `created_at`, `claim_token` | Link a proof to an appeal, enforce one open appeal, and record review and disposition. | Claimant receives their own masked history. Assigned moderation staff receive the details needed to decide. The public receives derived lookup status. | Withdrawal or disposition changes state and clears the current claim. The record and private reason remain. No scheduled purge. |
| `audit_log` | `id`, `actor_id`, `request_id`, `action`, `target_type`, `target_id`, `occurred_at` | Trace changes by request and historical actor or target ID. | Admin audit API exposes filtered metadata. Authorized operators can inspect the ledger. | Append-only. Account removal or anonymisation cannot erase historical IDs automatically. No retention expiry or supported row-deletion path. |
| `brands` | `id`, `name`, `kind`, `active` | Maintain the optional brand reference used by reports. | Public brand projection, report writer and operators. | Deactivate to remove from active choices. Referenced rows use restricted deletion. |
| `evidence_files` | `id`, `report_id`, `uploader_id`, `storage_key`, `mime_type`, `size_bytes`, `created_at` | Reserve metadata for the optional attachment feature. No evidence upload or file-storage lane is active. | No working application evidence read. The staff endpoint returns 404. Database operators can inspect the dormant table. | No upload, object lifecycle or deletion runbook. Do not populate the table under current scope. |
| `identifier_claims` | `id`, `identifier_id`, `user_id`, `status`, `verified_at`, `revoked_at`, `created_at`, `updated_at` | Record proven identifier ownership and revocation. | Ownership, appeal and merchant services. The public receives only permitted derived status. | Revocation marks the record. Foreign keys retain referenced claim history. No scheduled purge. |
| `identifier_lock_notes` | `id`, `identifier_id`, `actor_id`, `request_id`, `action`, `note`, `created_at` | Preserve the private explanation for a staff lock or unlock. | Authorized database storage and operational paths only. No public or admin-audit response returns the note. With separate roles the runtime only needs insert and sequence privileges. | Append-only with historical IDs. No supported purge, including for the note text. |
| `identifiers` | `id`, `type`, `normalized_value`, `lookup_key`, `status`, `cycle`, `report_count`, `anomaly_hold`, `last_flagged_at`, `status_changed_at`, `locked_by`, `locked_at`, `created_at`, `updated_at` | Resolve a normalized lookup and maintain moderation and risk state. | Restricted repository paths use raw values and lookup keys. Public lookup and feed receive projected or masked data. | Delisting closes the public warning and counting cycle. The raw value, lookup key and linked history remain. No scheduled purge. |
| `merchant_verifications` | `id`, `merchant_id`, `status`, `submitted_at`, `note`, `claimed_by`, `claimed_at`, `claim_expires_at`, `reviewed_by`, `reviewed_at`, `review_note`, `claim_token` | Record business verification requests and staff decisions. | Merchant owner receives verification state. Assigned staff can read the case note. Public profiles receive badge information. | The decision closes the claim. Case text and history remain. No scheduled purge. |
| `merchants` | `id`, `owner_id`, `slug`, `name`, `description`, `identifier_id`, `phone_verified_at`, `verification_status`, `badge`, `created_at`, `updated_at` | Display a merchant profile and link private ownership and verification state. | Owner and verification services receive authorized private state. Public profile shows approved fields and the published rating summary. | The owner can update profile fields. No implemented profile purge or automatic retention rule. |
| `otp_codes` | `id`, `user_id`, `scope`, `subject_key`, `code_hash`, `attempts`, `created_at`, `expires_at`, `closed_at`, `closed_reason` | Verify phone ownership in the authorized scope and cap attempts. | OTP verification service and authorized database operators. | Code validity defaults to 300 seconds. Expiry, consumption or lockout invalidates a code. No scheduled purge of retained rows. |
| `phone_prefixes` | `prefix`, `carrier`, `confidence`, `source_note` | Maintain non-personal carrier hints and the source confidence. | Prefix lookup and database operators where applicable. | Retained as reference data. Revise or remove through a reviewed reference-data change. |
| `rate_limit_counters` | `group_key`, `subject_key`, `window_start`, `count` | Enforce fixed-window quotas without storing raw quota subjects in the table. | Rate-limit service and authorized database operators. | Rows at least one hour past their window start qualify for deletion. The running service prunes on startup and hourly while the database is available. |
| `refresh_tokens` | `id`, `user_id`, `family_id`, `token_hash`, `issued_at`, `expires_at`, `rotated_at`, `revoked_at`, `replacement_id` | Rotate sessions, revoke families and associate replacement tokens. | Authentication service and authorized database operators. | Default validity 14 days. Rotation, logout and revocation affect use. No scheduled purge of token-family history. |
| `report_tags` | `report_id`, `tag_id`, `kind` | Associate reports with structured tags. | Report and moderation services. Public lookup and feed receive derived tags only where allowed. | Inherits report retention. Report deletion cascades to these associations. A tag referenced by a report cannot be deleted directly. |
| `reports` | `id`, `reporter_id`, `identifier_id`, `brand_id`, `cycle`, `channel`, `description`, `status`, `claimed_by`, `claimed_at`, `claim_expires_at`, `reviewed_by`, `reviewed_at`, `review_note`, `created_at`, `updated_at`, `claim_token` | Record a structured submission, eligibility and staff decision. | Reporter receives a masked receipt and their history. Assigned staff get limited case details. Public receives only permitted risk aggregates. | Retraction and appeal supersession change status and affect counting. They retain the row and text. No scheduled purge. |
| `review_replies` | `review_id`, `merchant_id`, `text`, `created_at` | Store one merchant reply for a review. | Merchant owner and review service. Published review output can include reply text. | Inherits review linkage. No implemented independent delete action or scheduled purge. |
| `review_tags` | `review_id`, `tag_id`, `kind` | Associate merchant reviews with structured tags. | Review and moderation services. Public published-review projection includes permitted tags. | Inherits review retention. Review deletion cascades to these associations. A referenced tag has restricted deletion. |
| `reviews` | `id`, `merchant_id`, `reviewer_id`, `rating`, `comment`, `comment_status`, `published`, `claimed_by`, `claimed_at`, `claim_expires_at`, `reviewed_by`, `reviewed_at`, `review_note`, `created_at`, `updated_at`, `claim_token` | Store the rating, comment moderation and publish state. | Review and assigned moderation paths. Public gets the permitted published rating, tags, approved comment and reply without reviewer identity. | Removing a review from public output or rejecting its comment does not purge private history. No scheduled purge. |
| `schema_migrations` | `version`, `filename`, `sha256`, `applied_at` | Track the application of exact migration bytes. | Migrator, operators and runtime readiness and health paths. Public health may return the migration version. | Retained for the database lifetime. No ordinary delete or rewrite path. |
| `tags` | `id`, `kind`, `code`, `label`, `active` | Offer consistent report and review categories. | Public active-tag projection, submission paths and operators. | Deactivate to remove from active choices. Referenced tags use restricted deletion. |
| `users` | `id`, `role`, `phone_normalized`, `password_hash`, `phone_verified_at`, `is_active`, `deleted_at`, `created_at`, `updated_at` | Authenticate and verify users, enforce roles and retain account status. | Auth service handles phone and password hash. Admin role operations and BFF session summary use limited metadata. | Schema supports soft deletion with phone, hash and verification time cleared. There is no account-erasure API or automated retention job. Historical IDs and foreign-key references remain. |

Four derived views have no independent stored rows or retention clocks. `public_lookup_status` exposes internal `identifier_id` plus `status`, `report_count`, `tags`, `last_flagged_at` to the runtime. `public_recent_flags` adds `masked_identifier` and `type`. Application responses omit the internal identifier ID. `public_merchant_profiles` carries `slug`, `name`, `description`, `badge`, `phone_status`. `public_published_reviews` carries `merchant_id` for internal filtering plus `id`, `rating`, `tags`, approved `comment`, `reply`, `created_at`.

## Minimise collection and disclosure

- Keep the current demo synthetic. Use only test identifiers and the isolated console sender. Keep evidence upload and real delivery providers outside this scope.
- Preserve strict response schemas and the masking verified in [QA-07](qa/wave-6-privacy.md). Keep raw values and lookup keys in authorized database paths. Hide report metadata below HIGH_RISK and omit reporter or reviewer identities from public output.
- Keep free text optional or limited to an authorized reason, note, comment or reply. The public merchant description, approved review comment and merchant reply can contain supplied prose. Before real use, decide how staff handle personal details, correction requests and accidental disclosures in those fields.
- Retain only required authorization and audit metadata. Keyed identifiers, counters and historical database IDs may still be linkable and need their own review. Masking, hashing, delisting and retraction leave records behind.

## Account removal and anonymisation path

There is no shipped end-to-end erasure or anonymisation operation. The following steps are design requirements for a separately reviewed implementation before real use.

1. Authenticate the requester, establish the subject and affected records privately, and decide whether preservation is lawful and necessary. Document the minimum permitted retention and the reason before changing data. Involve the authorized privacy contact.
2. Revoke all refresh families and close outstanding OTPs. Disable the account and clear its normalized phone, password hash and verification timestamp in one transaction under the existing soft-delete constraint. Test whether active access sessions and concurrent actions stop as intended; access-token validity alone cannot prove account removal.
3. Separate account removal from identifier removal. A report may concern a third party. For an identifier subject request, decide whether the lookup key, raw value, history or warning can be retained. Apply the approved correction, restriction, delisting or deletion workflow and recompute public state. Do not alter an audit or lock-note ledger through the ordinary runtime.
4. Trace linked submissions, cases, approved text, roles, historical IDs, counters, sessions, logs, provider backups, and recovery copies. Remove or redact eligible fields under a reviewed migration or controlled operator procedure. Respect foreign-key dependencies and document where append-only history or backups need separate treatment.
5. Verify the resulting public views, API responses, access and recovery behavior using synthetic fixtures. Record only a safe case ID and operation outcome in the deletion record. Preserve no extra identifiers in evidence of the request.

Dropping a disposable local schema removes its synthetic database rows. Hosted rollback, backups, provider log retention and the treatment of restored deleted records require separate operating evidence and a retention schedule.

## Logs and browser state

Browser forms send raw identifiers in request bodies kept out of URLs, browser storage and traces. Next.js stores session credentials in HttpOnly cookies. Server-side access to headers and IP-derived rate-limit inputs is transient except for approved counters and request metadata. PostgreSQL backup copies and provider request metadata need a distinct inventory before any real-data rollout.

The structured application logger uses safe events, timestamps, levels and request IDs. Keep identifiers, IP addresses, passwords, tokens, connection strings, free text and bodies out of diagnostic output. The dedicated synthetic console sender emits the OTP without the recipient phone in dev, test and demo only. It is disabled in prod. Review hosting access logs, operator consoles, client telemetry, backups and support reports separately. Their redaction and purge behavior is not proven by the application logger tests.

## Questions for Malawian counsel

- Who would be the controller and privacy contact? What processor contracts, notices, records, and regulator steps would apply to the operator and the chosen hosts?
- For section 8 of the Data Protection Act 2024, what lawful basis and specific purpose apply to lookup, third-party allegations, membership, verification, rate limiting, audit and each published output? Which parts should be removed or separated if a purpose has no sufficient basis?
- How would section 15(2) apply where a reporter supplies identifiers or assertions about another person? Which notice path, timing and exceptions may apply? What additional treatment does section 18 require for allegations or other potentially sensitive information?
- What are the allowed purposes and retention clocks for active warnings, retractions, appeals, unapproved text, auth history, audit notes and recovery copies? How should the operator handle preservation requests and disagreements about contested or incomplete records?
- What procedures and timelines should govern access, correction, objection, restriction, deletion and appeals? Which parties may receive complaint details and when?
- Under sections 38–39, what transfer and safeguard requirements would apply to the chosen hosting, remote operational access and backups? Which locations, transfer arrangements and evidence must the owner verify?
- What assessment, incident reporting, registration and ongoing review obligations apply before any real-data launch? What sample notice and workflow evidence should counsel review?

Confirm statutory references and current regulator guidance before relying on them. [Data Protection Act 2024](https://www.mca.ac.mw/mca-siteup/uploads/Data%20Protection%20Act%202024.pdf) · [Data Protection Authority downloads](https://www.dpa.mw/downloads/)

## Inventory check

Run this against a newly migrated disposable local database as a role that can see all application tables. The checker compares names only. It reads no business rows.

```sh
psql -X -qAt -F '|' -v ON_ERROR_STOP=1 -c "
  SELECT columns.table_name, columns.column_name
  FROM information_schema.columns
  JOIN information_schema.tables USING (table_catalog, table_schema, table_name)
  WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
  ORDER BY columns.table_name, columns.ordinal_position;
" | python scripts/privacy_inventory.py
```

Verification on 1 Jan 2027 used PostgreSQL 18.7 and a new database with migrations 001–015 and the synthetic development seed. All 22 base tables and 177 columns matched the inventory. The checker also failed as expected when supplied catalog rows omitted a documented column or added an undocumented column. The disposable database and server were removed afterward.
