# Wave 2 handoff

Wave 2 started on 29 Dec 2026 from `b644b9a9eef7544c9a8be8ccaed248861f74d281` at the owner's direction. At that point GitHub's `main`, `checkpoint/wave-one` and `feat/wave-one-foundations` pointed to the same commit. The Wave 2 branch now includes completed Wave 1 and its hardening through `8902e2ec4f176309403034646fabbd4a0860d491`. It retains the Wave 1 G1 record, runtime origin validation, safe handling of absent or invalid retry delays, and staged credential-file protection.

The owner authorized early Wave 2 implementation before G1. Use the [task cards](03-IMPLEMENTATION-PLAN.md) for individual dependencies and acceptance checks. Run combined checks from the reconciled branch using a disposable local PostgreSQL 18 database. The query-count suite requires the synthetic development seed.

## Frontend handoff

| Wave 1 work | Wave 2 caller | Reconciliation check |
| --- | --- | --- |
| FP-04 status components and public copy | FC-01 | Reuse the banner and existing primitives. Use the four strict lookup response branches, with risk metadata only for HIGH_RISK. |
| FP-05 route shell, public routes and navigation | FC-01, FA-01 | The Wave 1 shell owns route groups and placeholders. Replace only the lookup and auth page bodies on the reconciled base. Keep one heading and preserve shell navigation, loading, and safe error behavior. |
| FP-06 mock, BFF proxy, API clients and cookie helpers | FP-08, FA-01, then FC-01 | Take the merged client and cookie APIs. Confirm request ID round trip and Retry-After. Exercise the safe user summary and server-only session cookies with register and login fixtures. |
| FP-07 identifier schema and `LookupForm` | FC-01 | Reuse the controlled form after normalization parity passes in both languages. Send only the request body and keep identifier values out of URLs and query keys. |
| FC-01 lookup | ARC-11 | Run the calibration in a scratch copy when the real login page is available too. Record the intentionally introduced difference and its detection. |

For FP-06, check the authenticated proxy header interface in BP-04 before combining branches. Pass a single address from the trusted hosting boundary as `X-Forwarded-For` with server-side `X-Proxy-Auth`. Exercise the passthrough of the response's `X-Request-ID` and `Retry-After`. The Uvicorn launch must leave forwarded-address handling to the application. See [frontend spec §2](../spec/09-FRONTEND-SPEC.md#2-browser-and-backend-boundary) and [DX-6](../decisions.md#1-decisions-for-the-agent-build).

## Database and API sequencing

- The first database batch covers migrations 005–008. Keep the SQL tests for each migration in its own file while multiple writers are active. DB-10 can use the merchant schema, and DB-13 can use the report and appeal schemas.
- BA-01 and BA-02 consume `refresh_tokens.token_hash`, `otp_codes.subject_key` and `otp_codes.code_hash` as `bytea`. BA-02 closes the prior OTP slot and inserts its replacement in one transaction. BM-01 checks the active verified identifier claim under the identifier lock. BM-02 checks that staff do not decide their own verification request.
- DB-11 owns evidence storage in migration 011. DB-12 defines the generic trigger in 010. Apply the evidence trigger in 011 after the evidence table exists per [DB spec §3.9](../spec/04-DB-SPEC.md#39-audit-010). Coordinate these tasks as a pair so `dbtool` always sees a contiguous, runnable migration sequence. Verify the full audit suite with both migrations present.
- DB-13 needs the appeals schema from DB-09 to implement open-appeal precedence. Run the status scenarios after the required tables are in the same database. DB-15 owns 013 and must precede the performance indexes in 014 on the integration branch.
- BP-05 enables the public tags and brands routes. Its read-only audit repository uses the DB-12 schema and is ready for the later audit endpoint.
- BP-06 starts the pool in the background. Liveness reports an unavailable database with HTTP 200, and readiness returns HTTP 503 until the database and migration ledger are usable.

Use the [review checklist](04-WORK-STRUCTURE.md#7-reviewer-checklist-every-change) after rebasing. Record task completion only after the card's checks pass on the integrated candidate.

## G2 owner review

On 30 Dec 2026 the owner confirmed review and acceptance of the [synthetic seed scenarios](../../db/seed/README.md), the [schema ERD](../erd/erd-v1.md), and the [D7 review model](../decisions.md). The owner reviewed the Wave 2 implementation published through `b117bc4`. Automated coverage verification is recorded separately from this acceptance.

## G2 automated verification

The clean-main run of `python scripts/gate.py 2 --scratch-db ona_g2_integration --confirm-owner-checks` passed on 30 Dec 2026. It applied all 14 PostgreSQL 18 migrations, ran the seed and SQL checks twice, and passed 20 of 20 queue races. It also passed contract, backend coverage, frontend build, and browser checks. The [performance evidence](../perf/db-evidence.md) and [UI reviewer calibration](../ui/calibration.md) are linked from the gate.

The isolated Vitest 5.1.2 V8 provider measured 568 of 630 frontend statements and 403 of 462 branches. The session exchange covered 50 of 50 statements and 41 of 42 branches, and every credential and session proxy module met its floor. The development-only component preview is tested separately and returns 404 in deployed modes. The coverage provider was installed for validation outside the project manifests.
