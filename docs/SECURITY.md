# Security

## Passwords and sessions

New passwords must be 12 to 128 Unicode characters and cannot normalize to the account phone. Login accepts existing passwords up to 4,096 characters and uses the same invalid-credentials response and an Argon2 verification for a wrong password, a missing account, or an inactive account.

Password hashing uses the pinned Argon2id library defaults from DX-9. One hash uses 65,536 KiB, three passes, four lanes, a 16-byte salt and a 32-byte tag. Successful login upgrades hashes with older parameters. QA-06 measures the timing and memory cost in the deployed configuration.

Access and refresh credentials use the pinned PyJWT library with HS256 and separate token types. The default access lifetime is 15 minutes and the refresh lifetime is 14 days. Only the SHA-256 digest of a refresh credential is stored. Each successful refresh rotates it under a lock on the first token in its family and the presented row. Reuse revokes the family before the API sends its error response. Logout revokes that family. An already issued access token can remain usable until expiration while the account stays active.

The backend Session response carries credentials for the server-side BFF. The browser receives only the user summary from that boundary. The backend marks authentication responses `Cache-Control: no-store`. BA-04 adds request rate enforcement, and FA-01 uses the BFF cookie boundary.

On 1 Jan 2027, 12 focused local backend tests verified normal credential checks, login failure equivalence, refresh rotation and logout consistency, verification-code lifecycle and phone verification before reporting. They ran against synthetic records in disposable PostgreSQL 18.7. The browser exchange, cookie and origin checks are recorded in the [Wave 6 release audit](qa/wave-6-release-audit.md). QA-06 is still open.

## Synthetic registration codes

The console sender is available for `dev`, `test` and `demo` and accepts only the configured synthetic phone namespace. It writes one isolated console event with the six-digit code and omits the phone. OTP requests return the same acceptance body for known and unknown phones. No caller can use the console sender in `prod`.

Registration proofs bind the account and its canonical phone to a single purpose. The database stores a random per-proof nonce and a keyed digest. Resend replaces the open proof under an account lock. The TTL and allowed attempts come from `app_settings`. Verification updates the proof and account together, and failed attempts commit before the error response. Delivery is scheduled only after the issuance transaction commits. BA-04 adds per-phone and per-IP request limits.

## Threats covered

- Login budgets and uniform responses limit credential guessing and account discovery. The [local timing baseline](perf/auth-timing.md) compares unknown phones and wrong passwords.
- OTP guessing, replay, and delivery abuse are limited by short-lived single-use proofs, attempt ceilings and separate phone and IP budgets.
- Unauthorized access to account or staff routes is limited by the API role and ownership checks, server-owned browser sessions, and origin validation for browser writes.
- Public data disclosure is limited by strict response shapes, identifier masks, and restricted logging. Report spam is limited by verification, submission budgets, and eligibility rules for reports that affect risk status.

## Administration

The audit list returns only the event IDs, actor ID, operation, target metadata, UTC time and request ID. Filters are passed as SQL parameters; the signed page cursor binds to the operation and filters. Only active admins can read the list, and responses are not cached.

Role changes serialize under a transaction-level advisory lock. The service rechecks the actor's current role after acquiring that lock, locks the target user, refuses to demote the final active admin, and lets the database audit trigger record the actor and request in the same transaction. A request to set the current role is a no-op. Retained history cannot be reassigned after a user has been deleted.

## Request limits

The starting fixed windows come from DX-8. BA-04 applies them before route processing and returns a stable error with `Retry-After`. Counter keys represent a route group and a keyed subject. Logs omit the raw phone number, identifier, account key, and address. QA-08 tunes the limits using the planned release measurements.

| Group | Starting limit |
| --- | --- |
| Lookup | 20 per minute per IP and 200 per hour per authenticated account |
| Login | 5 per 15 minutes per phone and IP, and 20 per 15 minutes per IP |
| OTP request | 3 per 10 minutes per phone and 10 per hour per IP |
| Registration | 5 per hour per IP |
| Report submission | 10 per hour per account, plus the report service's daily limit |
| Reads | 120 per minute per IP |
| Auth, merchant writes, staff | 120 per minute per IP in each group; 20 writes per minute per authenticated account in each group |

A distributed or patient scraper can still obtain the public feed and query identifiers within its budgets. Only the public status and contract fields are exposed. The feed returns masks, and low-risk lookup responses omit tags, counts, and dates. Do not treat these ceilings as proof that enumeration is impossible.

## OWASP Top 10

This uses the [OWASP Top 10:2025](https://top10.owasp.org/2025/0x00_2025-Introduction/). Follow-up task IDs identify checks that still await later waves.

| Category | Existing control and follow-up |
| --- | --- |
| A01 Broken Access Control | Server-owned role checks, report ownership, strict response fields, exact browser origin for writes, and allow-listed proxy routes. QA-06 reviews auth and the BFF. |
| A02 Security Misconfiguration | Nonce CSP, no framing, hosted HSTS, privacy-safe errors, and explicit demo configuration. QA-15 verifies actual hosting settings. |
| A03 Software Supply Chain Failures | Pinned Python and Node dependencies and committed npm lockfile. QA-11 checks dependencies and the release security evidence. |
| A04 Cryptographic Failures | Standard library keyed lookup, approved JWT and Argon2id libraries, and TLS at the hosted boundary. Separate deployment secrets stay outside Git. |
| A05 Injection | Strict inputs and parameterized SQL. React renders plain text and frontend CSP restricts scripts. |
| A06 Insecure Design | Synthetic-only deployment boundary, minimal public fields, subject-scoped limits, and confirm-before-retract. QA-08 reviews rate-limit behavior. |
| A07 Authentication Failures | Uniform login errors, rotating refresh credentials, single-use verification proofs, and HttpOnly cookies. QA-06 reviews remaining cases. |
| A08 Software or Data Integrity Failures | Migration hashes and forward-only application, locked dependency versions, and strict contract fixtures. Deployment and rollback are verified in the release wave. |
| A09 Security Logging and Alerting Failures | Correlation IDs, restricted request logs, database audit history, and no raw identifiers in limiter logs. Live alert routing and retention are deployment-owner evidence. |
| A10 Mishandling of Exceptional Conditions | Transactional writes, fail-closed auth guards, safe fallback for unavailable API dependencies, and explicit optimistic rollback. |
