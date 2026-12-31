# 07 · API contract

Replacement specification authorized 20 Dec 2026, derived from the [task cards](../plan/03-IMPLEMENTATION-PLAN.md), [decisions](../decisions.md) and [product rules](03-PRODUCT-RULES.md). This is not the original contract. This Markdown controls; the OpenAPI document and fixtures must agree with it before an operation is enabled.

## 1. Conventions and errors

Paths below are relative to `/api/v1`. Use JSON except for 204 responses, which have no body, and explicitly approved evidence responses. Request and response objects are strict; unlisted fields are rejected, not silently forwarded. Use decimal strings for database bigint IDs and ISO 8601 UTC strings for timestamps. Omit fields not allowed for a status; do not use `null` as a placeholder for private values. List responses are `{items: T[], next_cursor: string | null}` unless otherwise declared. List cursors are opaque, bound to the operation, stable sort and filters. Default limit 20, range 1–50.

Every response has `X-Request-ID`. Errors are `{error: {code: string, message: string, request_id: string, details?: {field?: string, reason?: string}}}`; details are allow-listed validation hints, never the submitted value. A 429 has `Retry-After` in whole seconds. Set `Cache-Control: no-store` on lookup, auth, private responses and errors. Bearer credentials are accepted by the API and never exposed by the browser BFF.

| Status | Codes |
| --- | --- |
| 400 | `invalid_cursor` |
| 401 | `auth_invalid`, `invalid_credentials`, `token_invalid` |
| 403 | `forbidden`, `unverified_phone`, `self_report`, `own_shop` |
| 404 | `not_found`, `not_listed` |
| 409 | `conflict`, `duplicate_phone`, `duplicate_report`, `slug_taken`, `duplicate_review`, `claim_conflict`, `appeal_open`, `verification_pending`, `appeal_cooldown` |
| 422 | `validation_error`, `otp_wrong`, `otp_expired`, `otp_locked` |
| 429 | `rate_limited`, `daily_limit` |
| 500 | `internal_error` |
| 503 | `unavailable` |

All operations can return `internal_error` and `unavailable`. Authenticated operations also allow `auth_invalid` and `forbidden`. Mutation bodies, typed path parameters and typed query parameters can return `validation_error`. The per-operation table lists remaining errors. Assign each operation `x-roles` and `x-rate-limit-group` from the following sections. The group `none` is for service health only and is not a bypass for application routes.

## 2. Health, lookup and references

| Operation ID | Method and path | Access / limit group | Success | Additional errors |
| --- | --- | --- | --- | --- |
| health | GET `/health` | public / none | 200 Health | — |
| ready | GET `/ready` | public / none | 200 `{status: "ready"}` | `unavailable` when not ready |
| lookup | POST `/lookup` | public / lookup | 200 Lookup | `rate_limited` |
| listTags | GET `/tags` | public / reads | 200 `{items: Tag[]}` | `rate_limited` |
| listBrands | GET `/brands` | public / reads | 200 `{items: Brand[]}` | `rate_limited` |
| recentFlags | GET `/feed/recent-flags` | public / reads | 200 Page of Flag | `invalid_cursor`, `rate_limited` |

`Health`: BP-01 returns `{status: "ok"}` without a database connection. Starting in BP-06 it also returns `database: "up" | "down"` and `migration_version: integer | null`; liveness stays 200 while `/ready` returns 503 if the database cannot serve requests. Do not expose connection or version-of-dependency details. `IdentifierInput` is `{type: "phone" | "email" | "social" | "website", value: string}`. `lookup` takes `IdentifierInput`. Filters for `listTags` may include `kind: "scam" | "review"`; values outside the enum are rejected. Reference lists are sorted by label and ID. `Tag`: `{id, kind, code, label}`. `Brand`: `{id, name}`.

## 3. Reports

Role abbreviations used below: R = reporter, M = merchant, S = moderator, A = admin. Expand them to lowercase names; `public` is represented as `[public]`, not an empty allow-list.

| Operation ID | Method and path | Access / limit group | Success | Additional errors |
| --- | --- | --- | --- | --- |
| createReport | POST `/reports` | R, M / report_submit | 201 Report | `unverified_phone`, `self_report`, `duplicate_report`, `daily_limit`, `rate_limited` |
| myReports | GET `/reports/mine` | R, M / reads | 200 Page of Report | `invalid_cursor`, `rate_limited` |
| retractReport | POST `/reports/{id}/retract` | R, M / report_submit | 204 | `not_found`, `conflict`, `rate_limited` |

Create body: `{identifier: IdentifierInput, tag_ids: id[], channel: string, brand_id?: id, description?: string}`. Channel v1 values are `mobile_money`, `call`, `sms`, `social`, `website`, `other`. Tag IDs must be distinct report tags. `Report`: `{id, status, masked_identifier, created_at}`; status is `open`, `accepted`, `rejected`, `retracted` or `superseded`. Order newest `created_at`, then descending `id`. Do not disclose another user's report in an error.

## 4. Accounts and proof

| Operation ID | Method and path | Access / limit group | Success | Additional errors |
| --- | --- | --- | --- | --- |
| register | POST `/auth/register` | public / register | 201 Session | `duplicate_phone`, `rate_limited` |
| login | POST `/auth/login` | public / login | 200 Session | `invalid_credentials`, `rate_limited` |
| refresh | POST `/auth/refresh` | public / auth | 200 Session | `token_invalid`, `rate_limited` |
| logout | POST `/auth/logout` | public / auth | 204 | `rate_limited` |
| me | GET `/auth/me` | R, M, S, A / reads | 200 User | `rate_limited` |
| requestOtp | POST `/auth/otp/request` | public / otp | 202 `{status: "accepted"}` | `rate_limited` |
| verifyOtp | POST `/auth/otp/verify` | R, M / otp | 200 User | `otp_wrong`, `otp_expired`, `otp_locked`, `rate_limited` |

Register and login take `{phone: string, password: string}`. OTP request takes `{phone: string}` and gives equivalent accepted responses regardless of account existence. Authenticated OTP verification takes `{code: string}` and binds to the current user's phone and purpose. Refresh and logout take `{refresh_token: string}`. `User`: `{id, role, phone_verified: boolean}`. `Session`: `{user: User, access_token: string, refresh_token: string, token_type: "bearer"}` for trusted backend callers only; the BFF returns only the User object and sets server cookies. A newly registered user has `phone_verified: false`; verification itself does not issue tokens.

## 5. Moderation and appeals

| Operation ID | Method and path | Access / limit group | Success | Additional errors |
| --- | --- | --- | --- | --- |
| queueCounts | GET `/mod/queue/counts` | S, A / staff | 200 `{counts: QueueCount[]}` | `rate_limited` |
| claimQueue | POST `/mod/queue/claim` | S, A / staff | 200 Claim or 204 | `claim_conflict`, `rate_limited` |
| releaseQueue | POST `/mod/queue/release` | S, A / staff | 204 | `claim_conflict`, `rate_limited` |
| decideReport | POST `/mod/reports/{id}/decision` | S, A / staff | 204 | `not_found`, `claim_conflict`, `rate_limited` |
| lockIdentifier | POST `/mod/identifiers/{id}/lock` | S, A / staff | 204 | `not_found`, `conflict`, `rate_limited` |
| unlockIdentifier | POST `/mod/identifiers/{id}/unlock` | S, A / staff | 204 | `not_found`, `conflict`, `rate_limited` |
| readEvidence | GET `/mod/evidence/{id}` | S, A / staff | Disabled in the baseline | `not_found`, `rate_limited` |
| startAppeal | POST `/appeals/start` | R, M / otp | 202 `{status: "accepted"}` | `not_listed`, `appeal_open`, `appeal_cooldown`, `rate_limited` |
| createAppeal | POST `/appeals` | R, M / report_submit | 201 Appeal | `not_listed`, `appeal_open`, `appeal_cooldown`, `otp_wrong`, `otp_expired`, `otp_locked`, `rate_limited` |
| myAppeals | GET `/appeals/mine` | R, M / reads | 200 Page of Appeal | `invalid_cursor`, `rate_limited` |
| withdrawAppeal | POST `/appeals/{id}/withdraw` | R, M / report_submit | 204 | `not_found`, `conflict`, `rate_limited` |
| decideAppeal | POST `/mod/appeals/{id}/decision` | S, A / staff | 204 | `not_found`, `claim_conflict`, `rate_limited` |

`QueueKind`: `report`, `appeal`, `merchant_verification`, or `review_comment`. Queue count: `{kind, available: integer}`. Claim takes `{kind}` and returns `{kind, id, claim_expires_at, summary: string, claim_token, details}`. Each successful acquisition generates a new lowercase UUIDv4 claim token. Release takes `{kind, id, claim_token}`. Decision body: `{decision: "accept" | "reject", note: string, claim_token}`; note is nonblank, at most 1,000 characters, private. A stale, expired, mismatched or competing token returns `claim_conflict` without side effects, even for the same moderator. Lock/unlock take `{note: string}`; each note is persisted privately with actor and request metadata in the same transaction as the lock change. Appeal start takes `{identifier: IdentifierInput}` and requires publicly listed phone; create takes `{identifier: IdentifierInput, code: string, reason: string}`; `reason` is nonblank and at most 1,000 characters. `Appeal`: `{id, status, masked_identifier, created_at}`; status is `open`, `accepted`, `rejected` or `withdrawn`.

Claim details are strict staff-only objects, discriminated by `kind` matching the enclosing claim. Only the claimed case is returned; no account identity, lookup key or proof credential is included. Claims are no-store and must be cleared from browser memory on release, decision, expiry or session change. The fields are:

- `report`: `{kind, identifier_id: Id, identifier_type: IdentifierType, identifier_value: string, channel: ReportChannel, tag_labels: string[], description: string|null, brand: string|null, created_at: Timestamp}`.
- `appeal`: `{kind, identifier_id: Id, identifier_type: IdentifierType, identifier_value: string, prior_status: string, reason: string, created_at: Timestamp}`. Prior status is UNKNOWN, PENDING_REVIEW, HIGH_RISK or DELISTED.
- `merchant_verification`: `{kind, merchant_slug: string, merchant_name: string, note: string, submitted_at: Timestamp}`.
- `review_comment`: `{kind, merchant_slug: string, merchant_name: string, rating: integer 1–5, tag_labels: string[], comment: string, created_at: Timestamp}`.

## 6. Merchants, reviews and administration

| Operation ID | Method and path | Access / limit group | Success | Additional errors |
| --- | --- | --- | --- | --- |
| createMerchant | POST `/merchants` | M / merchant_write | 201 MerchantSelf | `unverified_phone`, `slug_taken`, `conflict`, `rate_limited` |
| myMerchant | GET `/merchants/me` | M / reads | 200 MerchantSelf | `not_found`, `rate_limited` |
| updateMerchant | PATCH `/merchants/me` | M / merchant_write | 200 MerchantSelf | `not_found`, `slug_taken`, `rate_limited` |
| requestMerchantOtp | POST `/merchants/me/phone/otp/request` | M / otp | 202 `{status: "accepted"}` | `not_found`, `rate_limited` |
| verifyMerchantPhone | POST `/merchants/me/phone/otp/verify` | M / otp | 200 MerchantSelf | `not_found`, `otp_wrong`, `otp_expired`, `otp_locked`, `conflict`, `rate_limited` |
| readMerchant | GET `/merchants/{slug}` | public / reads | 200 Merchant | `not_found`, `rate_limited` |
| submitMerchantVerification | POST `/merchants/me/verification` | M / merchant_write | 202 `{status: "pending"}` | `not_found`, `verification_pending`, `rate_limited` |
| decideMerchantVerification | POST `/mod/merchant-verifications/{id}/decision` | S, A / staff | 204 | `not_found`, `claim_conflict`, `rate_limited` |
| createReview | POST `/merchants/{slug}/reviews` | R, M / merchant_write | 201 Review | `not_found`, `duplicate_review`, `own_shop`, `rate_limited` |
| listReviews | GET `/merchants/{slug}/reviews` | public / reads | 200 Page of Review | `not_found`, `invalid_cursor`, `rate_limited` |
| replyReview | POST `/reviews/{id}/reply` | M / merchant_write | 204 | `not_found`, `conflict`, `rate_limited` |
| decideReview | POST `/mod/reviews/{id}/decision` | S, A / staff | 204 | `not_found`, `claim_conflict`, `rate_limited` |
| analyticsSummary | GET `/admin/analytics/summary` | A / staff | 200 Analytics | `rate_limited` |
| auditList | GET `/admin/audit` | A / staff | 200 Page of AuditEvent | `invalid_cursor`, `rate_limited` |
| changeRole | POST `/admin/users/{id}/role` | A / staff | 200 User | `not_found`, `conflict`, `rate_limited` |

Merchant create takes `{slug, name, description?}`; patch accepts at least one of those fields. Slug is 3–48 lowercase ASCII letters, digits and interior single hyphens, not `me`; name is nonblank up to 120 characters, description up to 500. Phone OTP request takes `{phone}`; verify takes `{code}` against the pending merchant-specific claim. Verification accepts `{note: string}` (same length as a decision note). `Merchant`: `{slug, name, description?: string, badge: "none" | "phone_verified" | "business_verified" | "trusted", phone_status?: PublicStatus}`. Public `Merchant` also includes `rating_summary: {review_count: integer, average_rating: number | null}`. Count all published reviews, round the average to two decimal places, and return null if the count is zero. Private `MerchantSelf` has the same base profile fields with `verification_status: "unverified" | "pending" | "accepted" | "rejected"` instead of the rating summary. Trusted requires business verification and at least five published reviews with an unrounded average of at least 4.5. Never return the phone, its lookup key, or private verification material.

Review create takes `{rating: integer, tag_ids: id[], comment?: string}`, with rating 1–5 and at least one distinct review tag. Replies take `{text: string}` (1–280 characters). `Review`: `{id, rating, tags: Tag[], created_at, comment?: string, reply?: string}`. Return only approved public comment/reply text. `Analytics`: `{reports: integer, high_risk: integer, open_appeals: integer, merchants: integer, trend: AnalyticsDay[]}`. The trend has seven consecutive UTC dates including today, oldest first. Each `AnalyticsDay` is `{date: YYYY-MM-DD, reports: integer, high_risk: integer}`. Reports count submissions on that date. High risk counts currently high-risk identifiers whose latest flag date was that date. Days without matching rows have zero counts. `AuditEvent`: `{id, actor_id: id | null, action: string, target_type: string, target_id: id, occurred_at, request_id: string | null}`; allowed filters: `action`, `target_type`, `actor_id`. Role change takes `{role: "reporter" | "merchant" | "moderator" | "admin"}` and must not remove the last active admin.

## 7. Token and rate-limit rules

Apply DX-8 starting limits to `lookup`, `register`, `login`, `otp`, `report_submit` and `reads`. For the added groups `auth`, `merchant_write`, and `staff`, use DX-8's read ceiling per IP as an outer bound, and apply an additional 20 per minute per authenticated actor for writes. Tune with QA-08. An exhausted fixed window returns only the safe error and a retry delay. Use DX-9 token lifetimes. Rotation is single-use; logout revokes the active family. Reusing a rotated token revokes that family. Check the current stored role and account state on protected operations.

## 8. Contract publication

For each table operation report its ID, method, path, strict request/response schema, access and rate group in OpenAPI; ship fixtures for every success status and named error. `readEvidence` has only errors until a separate change opens the feature. The mock sends fixtures with the declared status and headers; no placeholder success output. An unfinished operation must not be silently treated as supported by a real server.

## 9. Public shapes

`PublicStatus`: `UNKNOWN`, `PENDING_REVIEW`, `HIGH_RISK`, or `UNDER_APPEAL`. `Lookup` always has `{status: PublicStatus, message: string, appeal_available: boolean, links: {how_it_works: string, appeal?: string}}`. Links are same-site relative paths and never embed an identifier. `HIGH_RISK` additionally requires `{report_count: integer, tags: Tag[], last_flagged_at: timestamp}`. The other branches must not contain those fields. `Flag`: `{masked_identifier: string, type: IdentifierInput.type, report_count: integer, tags: Tag[], last_flagged_at: timestamp, status: "HIGH_RISK"}`; order by descending `last_flagged_at` and stable internal ID. The public body has no internal identifier ID. Text comes from the [frontend copy table](09-FRONTEND-SPEC.md#9-pinned-wording); `DELISTED` maps to `UNKNOWN` with no historical hint.
