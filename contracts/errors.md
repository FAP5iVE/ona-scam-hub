# API error codes

[The API contract](../docs/spec/07-API-CONTRACT.md) defines where each error can occur.
Every error uses the error envelope and returns the request ID. HTTP 429 also includes a
whole-second retry delay in the Retry-After header. Messages below are synthetic fixture examples.

| HTTP | Code | Fixture text |
| --- | --- | --- |
| 400 | `invalid_cursor` | This page reference is invalid. Start from the first page. |
| 401 | `auth_invalid` | Log in to use this feature. |
| 401 | `invalid_credentials` | Log in failed. Check your details and try again. |
| 401 | `token_invalid` | Your session has ended. Log in again. |
| 403 | `forbidden` | You do not have access to this action. |
| 403 | `own_shop` | You cannot review your own shop. |
| 403 | `self_report` | You cannot report an identifier you own. |
| 403 | `unverified_phone` | Verify your phone before using this feature. |
| 404 | `not_found` | We could not find that record. |
| 404 | `not_listed` | This identifier is not available for appeal. |
| 409 | `appeal_cooldown` | Wait before starting another appeal. |
| 409 | `appeal_open` | An appeal is already open for this identifier. |
| 409 | `claim_conflict` | That review claim is no longer available. |
| 409 | `conflict` | This record changed. Reload and try again. |
| 409 | `duplicate_phone` | An account already uses that phone number. |
| 409 | `duplicate_report` | An active report already exists for this identifier. |
| 409 | `duplicate_review` | You already reviewed this shop. |
| 409 | `slug_taken` | That shop address is already in use. |
| 409 | `verification_pending` | A verification request is already pending. |
| 422 | `otp_expired` | That code expired. Request a new code. |
| 422 | `otp_locked` | No attempts remain. Request a new code. |
| 422 | `otp_wrong` | That code did not match. |
| 422 | `validation_error` | Check your input and try again. |
| 429 | `daily_limit` | You reached the report limit for today. |
| 429 | `rate_limited` | Too many requests. Wait and try again. |
| 500 | `internal_error` | Something went wrong. Try again. |
| 503 | `unavailable` | The service is not ready. Try again shortly. |
