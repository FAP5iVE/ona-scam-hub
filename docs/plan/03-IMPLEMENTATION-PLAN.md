# 03 · Implementation plan

Task cards for every wave. Read `01` (rules) and `04` (lanes and task format) first. Each row is one local task. The coordinator assigns ready cards to agents, obtains independent review, and integrates only checked work into local `main`. Spec sections are in square brackets and refer to the files in `docs/spec/` (`03` rules, `04` database, `06` backend, `07` contract, `09` frontend, `13` quality). The wave order, gates and parallel map are in `02-ROADMAP.md`.

A task is ready when everything in **Needs** is on `main`. "Same wave, any order" means no dependency inside the wave unless Needs says so.

Migration numbers follow `04` §7 of the database spec exactly: 001 extensions, 002 settings, 003 users, 004 identifiers, 005 reports, 006 auth, 007 merchants, 008 appeals, 009 reviews, 010 audit, 011 evidence and rate limit, 012 status functions, 013 views, 014 indexes.

Decisions already taken for this plan are in `07-DECISIONS-DELTA.md`. The ones that change how a task is built are repeated in the card.

---

## Wave 0 · Ground (lane ARC, mostly serial)

Entry: owner has completed setup steps S-1 to S-10 and inputs I-1 to I-3 (see `OWNER-SETUP-GUIDE.md`).

| ID | Needs | Build | Done when |
|---|---|---|---|
| ARC-01 | – | Repo layout from `04` §2. `.gitignore` (env files, venvs, `node_modules`, `.next`, coverage, `db/seed/bulk_*.sql` outputs), `.gitattributes` forcing LF, `.editorconfig`, `.python-version` (3.12), `.nvmrc`, `README.md` stating honestly that the project is under construction with synthetic data. No licence file until I-3. The repo already holds early drafts (`backend/`, `db/`, `frontend/`, `docs/`, `_sandbox/`): move anything that is not part of the new layout into `archive/` (excluded from CI and guards) and start each part fresh from the specs. | tree matches `04` §2; fresh clone has no untracked noise after `git status` |
| ARC-02 | ARC-01 | Publish the replacement baseline authorized in CR-001: `03 04 06 07 09 13` under `docs/spec/`, with provenance and byte hashes in `docs/spec/SPEC-HASHES.txt`. Retain the plan pack. Use `docs/decisions.md` as the successor to the missing original `12`; record new decisions separately from recovered ones. Keep `docs/DEPENDENCIES.md` aligned to the stack register. | `scripts/guards.py` verifies the six replacements and fails when a spec file differs from its hash |
| ARC-03 | ARC-01 | `.env.example` with every KEY from `06` §4, blank values, one-line comments. `scripts/doctor.py`: checks tool versions (ENV-02, 03, 04), `psql` on PATH, server reachable, can create a scratch database, `pgcrypto` and `pg_trgm` can be created, every required key present. Never prints a secret value. | doctor exits 0 on the owner machine; exits non-zero with a plain message for each missing item |
| ARC-04 | ARC-01 | `scripts/dbtool.py` with commands `rebuild`, `apply <file>`, `seed [--bulk]`, `test`, `drop`, `status`. Uses `psql` with `ON_ERROR_STOP=1`. Reads `DB_NAME` or the URL from env. Records applied files in `schema_migrations` (the last statement of each migration does this per `04` §1) and stores a hash to refuse edits to applied migrations. Refuses any host that is not local unless `--remote` is passed, and `--remote` reads only `REMOTE_DATABASE_URL` from `.env.remote` (KEY-16); refuses `--bulk` with `--remote` (CON-14). `db/scripts/rebuild_dev.ps1` is a three-line wrapper. `test` runs `db/tests/*.sql` and fails on any line starting `FAIL`. | rebuild works on an empty migrations folder; each refusal has a test in `scripts/tests/` |
| ARC-05 | ARC-01 | `scripts/guards.py` with one function per rule, each with a failing fixture in `scripts/guards_tests/`. Rules: forbidden imports (`asyncpg`, ORMs); SQL built by f-string, `%` or `+` in `backend/app/repositories`, `db/queries`; manifests vs `docs/DEPENDENCIES.md`; real-looking phone numbers outside the synthetic block; `NEXT_PUBLIC_` on secret names; `dangerouslySetInnerHTML`; hex colours and arbitrary Tailwind values outside the tokens file; banned vocabulary (`05` §4) in copy, components and comments; `print(` in `backend/app`; `TODO` without a task ID; spec hash check; router importing a repository. | each rule has a passing and a failing fixture; `scripts/check` calls it |
| ARC-06 | ARC-01 | Define locally runnable checks for guards, database (PostgreSQL 18, rebuild, seed, SQL tests), backend (Python 3.12, pytest, coverage), frontend (Node 24, typecheck, lint, format, Vitest, build, Playwright), and secret scanning. Keep the CI workflow definition under version control so it can reuse these commands if remote operation is authorised later. Use the local review record from `04` §6 to verify independent approval of the actual diff before integration; no hosted checks or credentials are required. | all applicable local checks pass on the skeleton; deliberately breaking each check makes it fail; a missing review blocks integration |
| ARC-07 | ARC-02 | `contracts/openapi.v1.yaml` covering every endpoint, schema and error code in `docs/spec/07`. Each operation has `x-roles` (list of roles, or `public`), `x-rate-limit-group`, and the error codes it can return. `contracts/errors.md` lists every error code with HTTP status. `contracts/fixtures/<operationId>/<case>.json` for every success response and every error named in `07`. `scripts/contract_coverage.py`. | validator passes (`openapi-spec-validator`); coverage script confirms every endpoint row in `07` has a success fixture and every named error has an error fixture |
| ARC-08 | ARC-02, I-1 | `shared/public-copy.json` (four status strings, caution, report success, rate limit, auth failure, generic error exactly as in `09` §9). `shared/normalization-cases.json`: at least 12 cases per identifier type, including messy and invalid input, each with expected canonical value or expected rejection code. `shared/synthetic.md` declares the synthetic phone block and email domains. Phone rules come from the owner's D-PHONE-01 note or, if not supplied, from a drafted `docs/decisions/phone-rules.md` that the owner confirms (I-1). | file schema documented in `shared/README.md`; owner has confirmed the phone rules; no real-looking number present (guard) |
| ARC-09 | ARC-04, ARC-05, ARC-07 | `scripts/gate.py <n>` running the exit checks for wave n exactly as listed in `02-ROADMAP.md` §4. `scripts/check` wrapper (`01` §5). `scripts/status.py` (`--ready` lists unblocked tasks by lane by reading `Task:` trailers and the table IDs in this file, and leaves out tasks claimed by a local task branch, so agents do not pick the same one). | `gate.py 0` passes; `status.py` prints this file's tasks with correct done/ready/blocked on a test repo |
| ARC-10 | ARC-02 | `docs/ui/patterns.md` skeleton, `docs/ARCHITECTURE.md` skeleton with the request path diagram from the README, `docs/CONTRIBUTING.md` (local branches, review rules, how to read the plan). | files exist and are linked from `docs/plan/00-START-HERE.md` |

Gate G0: see `02` §4.

---

## Wave 1 · Foundations (DB, BP, BC, FP in parallel)

Entry: G0 passed. Lanes DB, BP, BC and FP start together. Inside DB the four migrations are a chain; everything else is parallel.

### Database

| ID | Needs | Build | Done when |
|---|---|---|---|
| DB-01 | ARC-04 | `db/migrations/001_extensions_and_helpers.sql`: `pgcrypto`, `pg_trgm`, `schema_migrations`, `set_updated_at()`. Id style is `bigint GENERATED ALWAYS AS IDENTITY` everywhere except the spec's uuid and composite-key exceptions (DX-5). [04 §1] | `dbtool rebuild` green; second rebuild green |
| DB-02 | DB-01 | `002_settings_reference.sql`: `app_settings` (every seed key and default from `04` §3.1), `tags`, `brands`, `phone_prefixes`, with their reference rows. Phone prefixes labelled `verified`, `observed` or `unverified` per D-PHONE-01; only prefixes with a cited source in `source_note` are `verified`. Brands are institutions (banks, telcos, mobile money, government, retailers), no people. [04 §3.1] | rows load; `UNIQUE(kind, code)` and `UNIQUE(id, kind)` exist; lowercased unique index on brand name |
| DB-03 | DB-01 | `003_users.sql` exactly per `04` §3.2 including the soft-delete CHECK. | every constraint has a failing statement in `db/tests/constraints_fail.sql` with the expected error in a comment |
| DB-04 | DB-01, DB-02 | `004_identifiers_claims.sql` per `04` §3.3: `identifiers` (D4 option c: `lookup_key bytea` length 32, restricted `normalized_value`), `identifier_claims` with both partial uniques and the verified CHECK. | every constraint covered in `constraints_fail.sql`; rebuild green through 004 |
| DB-05 | DB-01 | Test harness: `db/tests/` layout, a PASS/FAIL line convention (`SELECT CASE WHEN ... THEN 'PASS: name' ELSE 'FAIL: name' END`), `dbtool test` wiring, `db/README.md` (rebuild, run one file, folder map). | a deliberately wrong assertion makes `dbtool test` exit non-zero |

### Backend platform and domain

| ID | Needs | Build | Done when |
|---|---|---|---|
| BP-01 | ARC-03 | `backend/` skeleton per `06` §2: packages, pinned `requirements.txt` and `requirements-dev.txt`, `pyproject.toml` (ruff, mypy with `disallow_untyped_defs` on `app/`, pytest, coverage), `config.py` (pydantic-settings; fails fast naming the missing key), `logging_config.py` (JSON formatter, `request_id` contextvar, `configure_logging()`), `main.py` with `create_app()` and `GET /api/v1/health` that does not touch the database yet. [06 §1-3] | `scripts/check --lane BP` green; app boots; missing secret gives a clear start-up error; one log line parses as JSON |
| BP-02 | BP-01, DB-01 | `exceptions.py` (every class in `06` §5, each with `code`, `message`, `http_status`). `app/db/database.py`: class `Database` over `AsyncConnectionPool` created with `open=False` and opened in `open()`; `connection()` and `transaction()` async context managers; pool size from `DB_POOL_MAX`; generous connect timeout and a dead-connection check for the Neon cold start (read the psycopg_pool docs for the installed version). `app/db/session_context.py`: sets `app.actor_id` and `app.request_id` with `set_config(name, value, true)`, because `SET LOCAL` does not accept bind parameters. `tests/conftest.py` part 1: builds the test database once per session via `dbtool`, and a reset fixture that truncates data tables between tests but keeps reference tables (DX-3). [06 §3] | tests: good DSN opens, bad DSN raises a clear error; exception in `transaction()` commits nothing; actor setting is visible inside the same transaction and gone after it |
| BP-03 | BP-02, DB-02 | `repositories/base.py` (`BaseRepository[T]` with `fetch_one`, `fetch_all`, `execute_returning`, `class_row` factory, psycopg error translation: unique violation to `ConflictError`, foreign key to `NotFoundError` or `ConflictError`, check violation to `ValidationDomainError`). `app/cursor.py` (opaque base64 keyset cursor encode/decode; any malformed or tampered cursor raises `ValidationDomainError`). `app/settings_cache.py` (reads `app_settings`, 60 s TTL, injectable clock). | each helper has happy and failure tests; a real UniqueViolation is translated in a test; cache expiry is tested with a fake clock |
| BC-01 | ARC-08, BP-01 | `domain/enums.py`, `domain/normalization.py` (four normalisers and `normalize(type, raw)` returning `NormalizedIdentifier`; invalid input raises `ValidationDomainError` with a stable reason code), `domain/keys.py` (`lookup_key(type, normalized, hmac_key) -> bytes`). Pure functions, no database. [06 §3; 03 §3] | `tests/unit/test_normalization.py` loops over every row of `shared/normalization-cases.json`; extra tests for Unicode digits, trailing dots, tracking parameters; keys test with a known vector |

### Frontend platform

| ID | Needs | Build | Done when |
|---|---|---|---|
| FP-01 | ARC-03 | Scaffold `frontend/` with the version of Next.js (App Router, TypeScript, Tailwind, ESLint, `src/`) installed at this moment, pinned exactly; strict TypeScript with every strict flag that does not fight the framework; Prettier; Vitest + Testing Library; Playwright with chromium and `@axe-core/playwright`; folder map from `09` §3 created empty with `.gitkeep` removed once filled; `frontend/.env.example`; `docs/VERSIONS.md` listing each installed version and its docs URL; `server-only` installed. | `npm run build`, `lint`, `typecheck`, `test` green; one Vitest test of a pure function; Playwright runs one smoke test |
| FP-02 | FP-01 | Tokens from `05` §2 in the Tailwind theme and `globals.css`; token test asserting every contrast pair in `05` §2.1 meets its minimum; layout components (`Header`, `Nav` with keyboard-operable menu, `Footer`, `SkipLink`); `ui/` primitives (`Button`, `Input`, `Select`, `Textarea`, `FormField`, `Card`, `Badge`, `Alert`, `Spinner`, `Skeleton`, `LoadMore`) per `05` §3; inline SVG icon set (`05` §2.4); `/_kit` route that renders every primitive in every state and returns 404 unless `APP_ENV=dev`; `docs/ui/patterns.md` filled with every component. | keyboard walk of `/_kit` recorded in the review record; 360 px screenshot; no hex outside tokens (guard); axe clean on `/_kit` |
| FP-03 | FP-01, ARC-07 | `lib/schemas/{common,identifier,report,auth,merchant,review,appeal,moderation}.ts` response and request schemas generated by hand from the contract (strict objects). `lib/api/types.ts` contains only `z.infer` aliases. `lib/api/errors.ts` (`ApiError` with code, message, request id, details, `retryAfterSeconds`). `LookupResponse` is a discriminated union on `status`. [09 §4] | a test parses every success fixture and fails when a fixture gains an unlisted field such as `normalized_value`; error fixtures map to `ApiError` |
| FP-04 | FP-02, ARC-08 | `lib/copy.ts` (all strings; pinned ones imported from `shared/public-copy.json`), `components/status/{StatusBanner,TagChip,MaskedValue,CarrierBadge}` per `05` §3 and `09` §6. Banner receives its message from the API; it does not write wording. | test: `copy.ts` equals `shared/public-copy.json`; four statuses render their text; PENDING_REVIEW shows no tags, count or date; HIGH_RISK shows tags and the last flagged date; status is icon plus text plus colour |
| FP-05 | FP-02, FP-04 | Route groups and pages for every route in `09` §5, each with `loading.tsx` where it will fetch, plus `error.tsx`, `not-found.tsx`. Real content for `/how-it-works`, `/privacy`, `/terms` in plain English from `03` §5-§9, privacy and terms marked "Draft, pending review by a Malawian lawyer". Header nav by role (static for now). Demo notice bar (`05` §3). | every route renders; forced error shows the safe message without stack trace; static pages readable at 360 px |
| FP-06 | FP-03 | `tools/mock-api/` (Node `http`, no dependencies): serves `contracts/fixtures` by method and path, selects a case with header `X-Mock-Case`, honours `Retry-After` fixtures. `lib/api/server.ts` (server-only fetch to `API_BASE_URL`, forwards request id), `lib/api/client.ts` (browser fetch to `/api/proxy`, parses error envelope, 429 yields `retryAfterSeconds`), `app/api/proxy/[...path]/route.ts` with path allow-list, request id and client IP headers (including `PROXY_SHARED_SECRET`, DX-6), Origin check for non-GET, status and body streamed unchanged, BFF timeout longer than the API wake time. `lib/auth/cookies.ts` helpers with the flags in `09` §4. | tests: non-allow-listed path 404; foreign Origin POST refused; request id round trip; public call through proxy reaches the mock and returns the fixture |
| FP-07 | FP-03, ARC-08 | `lib/schemas/identifier.ts`: parse and normalise with Zod transforms to match Python for every row of `shared/normalization-cases.json`. `components/lookup/LookupForm.tsx` (controlled, type selector, validation on blur and submit, error linked by `aria-describedby`, no network). | Vitest loops over the shared file for all four types with zero failures; five new nasty inputs added to the file are accepted by both stacks (the Python test is re-run in the same task) |

Gate G1: see `02` §4.

---

## Wave 2 · Schema complete, data layer, auth core, frontend core

Entry: G1 passed. DB tasks split between two DB agents if available (DB-a: 005, 008, 012, 013, 014; DB-b: 006, 007, 009, 011, 010), numbers fixed so files never collide.

### Database

| ID | Needs | Build | Done when |
|---|---|---|---|
| DB-06 | DB-04 | `005_reports.sql`: `reports`, `report_tags` per `04` §3.4 with claim columns, reviewer CHECK, and the counting partial unique. Use the composite foreign key `(tag_id, kind)` to `tags(id, kind)` (adopted, `04` §4). | failing-statement cases for each constraint, including: second counting report by one reporter is refused, allowed after rejection or retraction; a review tag on a report is refused |
| DB-07 | DB-03 | `006_auth_tables.sql`: `otp_codes`, `refresh_tokens` per `04` §3.5. | cases for the one-live-code partial unique and token hash uniqueness |
| DB-08 | DB-04 | `007_merchants.sql`: `merchants`, `merchant_verifications` per `04` §3.6 with both partial uniques and the badge CHECK. | cases: second pending verification refused; two verified merchants on one identifier refused; `business_verified` without `verified` refused |
| DB-09 | DB-04 | `008_appeals.sql` per `04` §3.7 with `prior_status` and the open-appeal partial unique. | second open appeal on one identifier refused |
| DB-10 | DB-08, DB-02 | `009_reviews.sql`: `reviews`, `review_tags` (composite FK), `review_replies` per `04` §3.8. | duplicate review per reviewer and merchant refused; scam tag on a review refused |
| DB-11 | DB-06 | `011_evidence_rate_limit.sql`: `evidence_files` and `rate_limit_counters` per `04` §3.10. | constraint cases (MIME list, size range) pass |
| DB-12 | DB-06, DB-07, DB-08, DB-09, DB-10, DB-11 | `010_audit.sql`: `audit_log` append-only (trigger refuses UPDATE and DELETE), one generic audit trigger function reading `app.actor_id` and `app.request_id` and tolerating them unset, attached to every table listed in `04` §3.9. | `db/tests/audit_check.sql`: one audit row per INSERT, UPDATE, DELETE on each audited table; actor captured when set, NULL when not; UPDATE and DELETE on `audit_log` fail |
| DB-13 | DB-06, DB-02 | `012_status_functions.sql`: `independent_reporter_count`, `anomaly_hold_applies`, `recompute_identifier_status`, `mask_identifier` per `04` §5 and `03` §5, §7. Thresholds read from `app_settings` only. `db/tests/status_scenarios.sql`: one block for every scenario in `04` §9 (0, 1, 2, 3, 4 counting reports; duplicate attempt; same reporter twice; rejected report dropping HIGH_RISK; burst from new accounts holding at PENDING_REVIEW; reporter who owns the number; appeal accepted then fresh cycle; under-age account; daily limit). | all scenarios print PASS; changing one `app_settings` value flips the matching scenario (a test does this); a short note on stored versus derived status with a drift-check query in `docs/decisions.md` |
| DB-14 | DB-12, DB-13 | `db/seed/dev_seed.sql` (about 200 synthetic rows per `04` §10; 30 users with 4 staff, 6 merchants, accounts of different ages; HMAC computed with `hmac()` using a psql variable from `IDENTIFIER_HMAC_KEY`, never hard-coded). `db/seed/README.md`: table of scenario to identifier to expected status. `dbtool seed` and `rebuild` run it. | rebuild plus seed from empty is repeatable; every `04` §9 scenario has seed data; guard finds no real-looking numbers |
| DB-15 | DB-13 | `013_views.sql`: the four views in `04` §5. | selecting every column of each public view shows no `normalized_value` or `lookup_key`; a test queries `information_schema` for forbidden columns |
| DB-16 | DB-14, DB-15 | `db/queries/a_joins_aggregates.sql` (A1-A10) and `b_windows_ctes.sql` (B1-B6) per `04` §8, each with a header comment: purpose and expected row count. `db/tests/query_counts.sql` asserts each expected count, derived from `db/seed/README.md` and not from running the query. | all counts match; B1 and B2 correct on ties and on one-report identifiers; B5 is an `UPDATE ... RETURNING` with `SKIP LOCKED` |
| DB-17 | DB-16, DB-12 | `db/tests/race_claim.py`: two real connections, one holds a transaction open, the second claims; asserts different rows and the output saved to `db/tests/race_notes.md`. Lost-update demonstration for the status recompute. | run 20 times with no duplicate claim |
| DB-18 | DB-15 | `db/seed/bulk_1m.sql` (generate_series, about 1M identifiers and enough reports to matter, synthetic, local only), `014_performance_indexes.sql` with exactly the indexes of `04` §6 each tied to a query in a comment, `db/queries/c_scale.sql` (C1-C4). `docs/perf/db-evidence.md`: EXPLAIN ANALYZE summary line and one sentence per plan, before and after each index. | lookup at 1M rows is index-backed and a clear multiple faster than the sequential scan (both timings recorded); trigram search returns planted look-alikes and one explained false positive; bulk can be built and dropped with one `dbtool` command |
| DB-19 | DB-18 | `scripts/erd.py` reads the live schema and writes `docs/erd/erd-v1.md` (Mermaid); `db/README.md` complete. | diagram lists every table and foreign key in the database |

### Backend

| ID | Needs | Build | Done when |
|---|---|---|---|
| BP-04 | BP-03 | `create_app()` with lifespan (opens and closes `Database`), versioned router prefix, router registry in `api/routers/__init__.py`, `middleware/request_id.py`, global handlers (DomainError to the envelope in `07` §1; unexpected error to a generic 500 with request id and no traceback), `api/deps.py` (`get_settings`, `get_db`, per-request transaction, `client_ip` that trusts the forwarded address only when `X-Proxy-Auth` matches `PROXY_SHARED_SECRET`, constant-time compare, DX-6). CORS from settings, empty by default. [06 §2-3] | tests: envelope shape identical for every exception type; forced crash returns the generic body; spoofed forwarded header without the secret is ignored; request id in log and response header |
| BP-05 | BP-04, DB-02 | `repositories/tags.py`, `brands.py`, `audit.py` (read only, keyset). `GET /tags`, `GET /brands`. `tests/api/test_contract_drift.py`: generated OpenAPI paths, methods, status codes and response field names equal `contracts/openapi.v1.yaml`; every success fixture validates against its response model. | drift test green for implemented routes and reports unimplemented ones as expected failures listed in one place |
| BP-06 | BP-04 | `/health` returns database state and the migration version (`07` §2); `/ready`. Coverage configured with thresholds from `13` §3. `tests/logging/test_no_leaks.py`: a request storm with secret-looking values (password, token, OTP, identifier, description text) and an assertion that no log line contains them. | leak test fails when a log line is added that prints a body (prove once, then revert) |
| BC-02 | BC-01, DB-14, BP-02 | Parity test: `lookup_key` bytes equal `hmac(...)` from the database for every seed identifier. | test green; mismatch raises a clear message naming the identifier id |
| BC-03 | BC-02, DB-13, DB-15, BP-03 | `domain/models.py` (public and full variants), `repositories/identifiers.py` (`get_by_lookup_key` public fields only, `get_full_by_id`, race-safe `get_or_create` using `INSERT ... ON CONFLICT` and a re-select, `set_status_fields`, `list_feed_masked` keyset), `repositories/reports.py` (`create_with_tags`, `get`, `list_by_reporter`, `retract`, `list_counting_for_identifier`, `mark_superseded_for_identifier`). [06 §4] | tests per method: happy and failure; concurrent `get_or_create` returns one row; duplicate counting report raises `ConflictError`; re-file after rejection works; a failing tag insert rolls back the report |
| BC-04 | BC-03 | `domain/status_copy.py` (wording from `shared/public-copy.json`, one place), `services/status_service.py` (calls SQL `recompute_identifier_status` in the caller's transaction and reads the row back). | pinned-string test reads the shared file; service test for each status from seed data |
| BA-01 | BP-04, DB-03, DB-07 | `security/passwords.py` (argon2: hash, verify, needs_rehash; parameters recorded in `docs/SECURITY.md`; password rules: length, not equal to phone), `security/jwt_tokens.py` (typed claims `sub`, `role`, `jti`, `type`, `exp`, `iat`), `repositories/users.py` and `tokens.py`, `services/auth_service.py` and `token_service.py` (rotation on every refresh; reuse of a rotated token revokes the family; only hashes stored), routes `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`. Login, unknown phone and wrong password give the same 401 body and similar timing (dummy hash verify). | tests: duplicate phone 409; uniform 401; expired, tampered, wrong-type, revoked and replayed tokens; replay kills the family and the next legitimate refresh fails; password never appears in logs (leak test) |
| BA-02 | BA-01 | `security/otp_sender.py` (`OtpSender` ABC and `ConsoleOtpSender`, active only for `ENV` in `dev`, `test`, `demo`; refuses in `prod`; writes through a dedicated logger that the leak test allows only for these environments, DX-7), `repositories/otp.py`, `services/otp_service.py` (6 digits via `secrets`, hashed, TTL and attempts from `app_settings`, older codes invalidated, uniform responses), routes `/auth/otp/request` and `/auth/otp/verify` setting `phone_verified_at`. | tests: wrong code increments attempts; locks at the limit with the right error; expired; reused; new request invalidates old; response identical for known and unknown phone |
| BA-03 | BA-01 | `get_current_user` (decode, load, active check), `require_role(*roles)`, `require_verified_phone` in `api/deps.py` (BA appends, BP owns the file; one task, BP reviews). Role matrix test generated from `x-roles` in the contract: every operation, every role, expects 401 or 403 or allowed. | matrix runs over every implemented route and fails when a route is missing `x-roles`; deactivated user's valid token is refused |

### Frontend

| ID | Needs | Build | Done when |
|---|---|---|---|
| FP-08 | FP-06 | `lib/query/provider.tsx` (QueryClient created once per browser session, deliberate defaults), `lib/query/keys.ts` (all keys from `09` §4; no raw identifier in any key), `lib/format.ts`, `lib/constants.ts`. | key factory unit tests; provider test |
| FC-01 | FP-07, FP-08, FP-04 | `/` lookup page: `LookupForm` to proxy to Zod-parsed response to `StatusBanner` via `LookupResult`. `POST /lookup` is a mutation. States: idle, pending, four statuses, invalid input, 429 with countdown from `Retry-After`, network error, slow wake notice after 4 s. Pinned wording only. | component tests with the mock for every status and case; network scan test: no identifier in any URL; response bodies contain no private field |
| FA-01 | FP-06, FP-03, FP-02 | `lib/schemas/auth.ts`, `app/api/auth/{login,register,logout}/route.ts` (set `ona_at` and `ona_rt` with flags from `09` §4, return only `{id, role, phone_verified}`), pages `(auth)/login`, `register`, `verify-phone` with resend cooldown. Mock API gains token-issuing fixtures for these cases. | tests: one uniform failure message; `Set-Cookie` is HttpOnly; response body has no token; OTP wrong, expired and locked states |
| ARC-11 | FC-01 | UI reviewer calibration per `05` §7 step 7: plant one deliberate difference in a scratch copy of the login page (kept outside the repo) and confirm the reviewer brief reports it; update the reviewer prompt in `08` if not. | recorded in `docs/ui/calibration.md` |

Gate G2: see `02` §4.

---

## Wave 3 · Public API, auth hardening, report flow, first deploys

Entry: G2 passed.

### Backend

| ID | Needs | Build | Done when |
|---|---|---|---|
| BC-05 | BC-04, BP-05 | `schemas/common.py`, `schemas/identifiers.py` (identifier input as one validated type that calls `normalize`; response models with `extra="forbid"`), `schemas/reports.py`. | 15 messy inputs per type accepted or rejected as predicted by `shared/normalization-cases.json`; extra fields rejected; description over 1000 characters rejected; no response model can carry `normalized_value` |
| BC-06 | BC-05, BA-03 | `services/lookup_service.py` and `POST /lookup`: normalise, key, public view, shape by status (DELISTED returns as UNKNOWN; tags, counts and dates only for HIGH_RISK; `appeal_available`; `links`). [07 §2, §9] | seeded identifiers with 0, 1, 2, 3, 4 counting reports return the right status; PENDING JSON contains no tags, counts or dates; contract fixtures validate |
| BC-07 | BC-06 | `services/report_service.py` and `POST /reports`, `GET /reports/mine`, `POST /reports/{id}/retract`. In one transaction: validate tags and brand (and tag kind), get-or-create the identifier, insert report and tags, recompute status. Errors `self_report`, `daily_limit`, `duplicate_report`, `unverified_phone`. Retraction recomputes and can drop HIGH_RISK. | tests: success; each error; concurrent double submit creates one report; three eligible reporters flip a lookup to HIGH_RISK; an under-24-hour account does not count; retracting another user's report is 403 |
| BC-08 | BC-07 | `GET /feed/recent-flags`: HIGH_RISK only, keyset, masking done by `mask_identifier` in SQL (decision logged), `limit` default 20 max 50. | masking tests per type; pages stable with ties and no duplicates across boundaries; bad cursor gives the right error; feed JSON contains no full identifier |
| BC-09 | BC-08 | Integration test suite for the 12 MVP scenarios in the old `08` Sat 19 Dec block (lookup in five statuses, report success and failure, feed, retract, bad cursor). Drift test shows lookup, report, feed, retract in sync with the contract. Coverage report. | suite runs with one command from a clean venv; coverage meets `13` §3 for the touched modules |
| BA-04 | BA-02, BP-04 | `services/rate_limit_service.py` on `rate_limit_counters` (fixed window) and `middleware/rate_limit.py` or a dependency. Apply by `x-rate-limit-group` from the contract. Defaults in DX-8. 429 with `Retry-After`; log key class, never the raw identifier. | tests: 100 lookups produce 429s; window resets; groups are independent; login limited by IP and by phone; timing comparison script for unknown phone versus wrong password recorded |
| BA-05 | BA-04 | `docs/SECURITY.md` first version: OWASP Top 10 table with the control or the task that adds it, the threat list, argon2 parameters, rate-limit numbers, what a patient scraper could still obtain. Register to OTP to verified to report end-to-end test. | every OWASP row has a control or a dated task; end-to-end test green |

### Frontend

| ID | Needs | Build | Done when |
|---|---|---|---|
| FC-02 | FC-01, FA-01 | `lib/schemas/report.ts`, `components/report/{ReportForm,TagPicker,ChannelSelect}`, `/report` page using cached tags and brands queries, double-submit protection, success screen with the pinned copy (never a count), description counter with a no-names warning. All four server errors mapped to specific UI. | ten invalid submissions each show the right message; each server error maps to its UI; keyboard test for `TagPicker` |
| FC-03 | FC-01 | `/feed`: first page on the server, `useInfiniteQuery` seeded from it, `LoadMore` button (no scroll trigger). | end state, empty state and tie handling tested against the mock; Playwright asserts no full identifier in any response or DOM text |
| FC-04 | FC-02, FA-02 | `/account`: my reports with masked value and status chips, retract with confirm and optimistic update that rolls back on error. | rollback test; masked value only |
| FA-02 | FA-01, FP-06 | `lib/auth/session.ts` (`getSession`), `middleware.ts` or `proxy.ts` as the installed Next.js version requires, guarding `(account)`, `(merchant)`, `(mod)`, `(admin)` with the role check, refresh-once-and-replay in the proxy, logout clears cookies and calls the backend, header links by role. | tests: unauthenticated `/account` redirects to `/login` with return path; mod route as normal user redirects; expired access with valid refresh succeeds invisibly; replayed refresh logs the user out; tokens absent from storage and `document.cookie` |
| FP-09 | FP-05 | `next.config.ts` security headers: CSP with nonce, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, frame protection; HSTS only when `APP_ENV` is `demo` or `prod`. [13 §1] | header test on every page type; no inline script without nonce |

### Deployment skeletons

| ID | Needs | Build | Done when |
|---|---|---|---|
| QA-01 | BP-06, S-11, S-13 | Run by the owner or by an explicitly authorised deployment agent with temporary credentials. Deploy the FastAPI app to Render Free with `DATABASE_URL` set there; apply migrations to Neon with `dbtool apply --remote` and the small seed only. Record in `docs/DEPLOY.md`: extensions worked (V4), wake time after idle for API and database, region and round-trip time (V5), direct versus pooled string result, whether a card was asked (V1), supported Python version (V3). | `/api/v1/health` returns 200 on the public URL with the migration version; findings written with dates |
| QA-02 | FP-06, QA-01, S-12 | Deploy the frontend to Vercel Hobby with `API_BASE_URL` pointing at Render and `PROXY_SHARED_SECRET` set on both; a Route Handler returns the API health. Record Vercel terms and seat findings (V2, V7). | the public page shows API health through the BFF; findings written |

Gate G3: see `02` §4.

---

## Wave 4 · Moderation, appeals, merchants, reviews, admin, and the matching screens

Entry: G3 passed. Backend lanes BC, BA, BM and frontend lanes FC, FA work at the same time. The moderation queue registry (BC-11) is the one internal sync point for BM.

### Backend

| ID | Needs | Build | Done when |
|---|---|---|---|
| BC-10 | BC-07 | `domain/status_machine.py`: pure transition table (status by event to status; illegal moves raise `BusinessRuleError`). `StatusService` enforces it and still calls the SQL recompute. Tune D5: add synthetic abuse scenarios (three new accounts within five minutes, accounts created together, one reporter splitting across days); record the final numbers and reasoning in `docs/decisions.md` and update `app_settings` defaults through a seed change, not code. | each abuse scenario ends in the intended status; changing a setting changes the outcome; transition table tested for every legal and illegal pair |
| BC-11 | BC-10, BA-03 | `repositories/moderation.py` (`claim_next(kind)` with `SKIP LOCKED`, release, queue counts, expiry of abandoned claims after DX-9 minutes), a queue-kind registry so other lanes add kinds, `services/moderation_service.py`, `routers/moderation.py`: `/mod/queue/counts`, `/mod/queue/claim`, `/mod/queue/release`, `/mod/reports/{id}/decision`, `/mod/identifiers/{id}/lock` and `/unlock`, `/mod/evidence/{id}` returning 404 until evidence exists. Decision and actor set in one transaction so the audit row has the actor. | tests: two moderators claiming at the same time get different items (run 20 times); non-moderator 403; decision writes an audit row with the actor; rejecting the third report drops HIGH_RISK; locked status survives recompute |
| BC-12 | BC-11, BA-02 | `repositories/appeals.py`, `services/appeal_service.py`, `routers/appeals.py` (`/appeals/start`, `/appeals`, `/appeals/mine`, `/appeals/{id}/withdraw`) and `POST /mod/appeals/{id}/decision`. OTP proof must be for the identifier's phone and creates a verified claim. Accept: DELISTED and counting reports superseded. Reject: recompute and cooldown (`appeal_cooldown_days`). | tests: wrong owner or OTP; second appeal while open; appeal in cooldown; accept then a new report starts a fresh cycle; withdraw; lookup output matches the wording table at every step; audit row for every step |
| BM-01 | BP-05, BA-03, DB-08 | `repositories/merchants.py`, `services/merchant_service.py`, `routers/merchants.py` per `07` §6: create profile with slug rules, `GET/PATCH /merchants/me`, phone OTP verify, public `GET /merchants/{slug}`. One verified claim per identifier. A flagged merchant phone still appears flagged in lookup. | tests: duplicate slug 409; state transitions; public profile has no private fields; flagged merchant still flagged |
| BM-02 | BM-01, BC-11 | `POST /merchants/me/verification`; merchant verification joins the moderation queue as a registered kind; `POST /mod/merchant-verifications/{id}/decision`; badge levels `phone_verified` and `business_verified`. | tests: second pending verification refused; moderator decision sets verification status and badge; audit trail |
| BM-03 | BM-01, BC-11, DB-10 | `repositories/reviews.py`, `services/review_service.py`, routes in `07` §6: create review (1+ review tag, rating, optional comment pending), `GET /merchants/{slug}/reviews` keyset published only, `POST /reviews/{id}/reply` once per review, `POST /mod/reviews/{id}/decision`. Badge threshold function for `trusted` (numbers set in the review record and logged) recomputed when reviews change. | tests: one review per reviewer; own shop forbidden; scam tag on a review refused; removed reviews hidden; comment pending until approved; public list never shows pending comments or reviewer identity |
| BM-04 | BM-03, BC-10 | `repositories/analytics.py`, `services/analytics_service.py`, `GET /admin/analytics/summary` (aggregates only). | each number equals a raw SQL count (test runs both); non-admin 403 |
| BA-06 | BA-03, BP-05 | `GET /admin/audit` (filters, keyset), `POST /admin/users/{id}/role` (audited), rate limits applied to all new route groups. | role change writes an audit row; matrix test still green with all routes |
| BM-05 | BM-03 | COULD, only if the roadmap's cut order allows: evidence upload with `EvidenceStorage` interface, local-folder implementation, 5 MB limit, MIME check, random names, access check on download. Skipped unless the owner opens it (`02` §6). | if built: size, type and access tests; otherwise a line in `docs/decisions.md` recording the cut |
| ARC-12 | BC-12, BM-04, BA-06 | Contract freeze: reconcile `07` and `contracts/` with the implemented API, bump `contracts/openapi.v1.yaml` to `1.0.0`, tag `contract-v1.0`. | drift test has no expected failures left; fixtures regenerated by a reviewed script only where the real shape differs, each change in the review record |

### Frontend (against the mock until wave 5)

| ID | Needs | Build | Done when |
|---|---|---|---|
| FC-05 | FA-02, FP-08 | `(mod)/mod`: `QueueCounts` with polling, claim button, `ClaimPanel` per kind (`ReportReview`, `AppealReview`, `VerificationReview`, `CommentReview`), each with `DecisionForm` requiring a note. 204 empty queue, claim expiry, decision conflict. Private values rendered only here; `gcTime` short; cache cleared on decision. | component test per kind; Playwright with two moderators against the mock claiming at once |
| FC-06 | FC-01, FA-02 | `/appeal` multi-step page (start, code, reason, submitted, under review, accepted, rejected); `LookupResult` shows "Is this your number?" when `appeal_available`; handles `not_listed`, `appeal_open`, `appeal_cooldown`, `otp_wrong`, `otp_expired`. | each error shows its message; wording equals the shared file |
| FA-03 | FA-02 | `lib/schemas/merchant.ts`, `(merchant)/merchant/onboard` multi-step (profile with slug, phone code, verification submission), recoverable per step, `(merchant)/merchant/dashboard` and `verification` status pages. | tests: step navigation, `slug_taken`, OTP errors, pending, verified, rejected states; reload mid-flow lands sensibly |
| FA-04 | FA-03, FP-04 | `/m/[slug]` as a Server Component: 404 for unknown slug, `generateMetadata` (title, description, Open Graph) written for a WhatsApp-style preview, copy-link button with visible confirmation, `MerchantCard`, `RatingSummary`, `BadgeLabel`, `ReviewList` with `LoadMore`. | test: a flagged merchant phone still shows the flag regardless of badge; page source contains metadata; Lighthouse numbers recorded |
| FA-05 | FA-04 | `lib/schemas/review.ts`, `ReviewForm` (rating as an accessible radio group, review tags via `TagPicker`, optional comment with counter), `ReplyForm`. Errors `duplicate_review`, `own_shop`; scam tags never offered. | tests: duplicate review, own shop, long comment, pending-comment message; pending comments never shown publicly |
| FA-06 | FA-02, FP-08 | `(admin)/admin`: `SummaryCards`, `BarList` (CSS bars with text values), `TrendTable`; `/admin/audit` with filters and keyset load more; role change form with confirm. | non-admin redirected and proxy refuses; table has caption and headers; numbers displayed match the fixtures |

Gate G4: see `02` §4. Scope is frozen after G4 except fixes.

---

## Wave 5 · Integration (frontend meets the real backend)

Entry: G4 passed.

| ID | Needs | Build | Done when |
|---|---|---|---|
| QA-03 | G4 | Point the frontend at the real backend locally (`API_BASE_URL`), seeded database. Playwright journeys from `09` §10: (1) lookup each status with seeded identifiers; (2) register, verify, login, three reports from three seeded accounts, HIGH_RISK appears; (3) appeal; (4) merchant verification and review; (5) moderator decision; (6) axe scan of every top-level page; (7) no unmasked identifier in any response from the feed. The same suite also runs against the mock as part of the local checks. | all journeys green against the real stack, twice in a row |
| QA-04 | QA-03 | Round-trip proof: record real responses for every endpoint, assert each parses through the Zod schemas and matches the fixture shape. Any difference becomes a CR or a bug, never a silent edit. | zero unexplained differences; the comparison result is recorded in an appendix of `docs/ARCHITECTURE.md` |
| QA-05 | QA-03 | Triage: every failure from QA-03 and QA-04 becomes a bug task in the owning lane (`BC-fix-NN` style, same trailer rule). Fix, re-run. Remove `/_kit` (or keep it dev-only if the owner agrees at the gate). Scope freeze note. | fix list empty or each remaining item deferred with a reason in `docs/decisions.md` |

Gate G5: see `02` §4.

---

## Wave 6 · Hardening (QA lane; reviewers must not have authored the code they review)

Entry: G5 passed. Tasks are independent and run in parallel.

| ID | Needs | Build | Done when |
|---|---|---|---|
| QA-06 | G5 | Adversarial review of auth, session and BFF code. Write `scripts/attack_local.py`: wrong passwords, unknown phones, replayed refresh token, forged role claim, tampered cursor, oversized bodies. Record results; fix open items by priority with a regression test for each. | every attack fails for the expected reason; `docs/SECURITY.md` rows all closed or accepted in writing with a date |
| QA-07 | G5 | Privacy and masking review of lookup, report, feed and merchant pages against `03` §9 and `13` §2. Scan every public response for forbidden fields. | review notes committed; any leak fixed with a test |
| QA-08 | G5 | Load the 1M bulk data into a scratch database. EXPLAIN ANALYZE the five hot queries (lookup, feed, report insert plus recompute, queue claim, merchant page); fix the worst by index or rewrite. `scripts/load_lookup.py` (async httpx, N lookups at a chosen rate, p50 and p95, point where the limiter engages). Frontend: production build size of `/`, Lighthouse mobile on `/` and `/m/[slug]`. | budgets in `13` §3 met or each miss explained with a plan, numbers in `docs/perf/` |
| QA-09 | G5 | Observability: `/health` and migration version, log sample review for leaks, request storm leak test extended, the three questions answerable from a real log sample (why a request failed, who changed a status, is the database reachable). | leak test green; questions answered in `docs/RUNBOOK.md` with the log queries |
| QA-10 | G5 | Accessibility: axe on every top-level page, keyboard-only walkthrough, Slow 3G run of lookup and report, 360 px and 320 px, 200 percent zoom, `prefers-reduced-motion`. Fix every serious or critical finding. | zero serious or critical axe violations; manual pass notes committed |
| QA-11 | G5 | Headers, CSP, cookie flags, Origin check coverage, CORS empty, secret scan of full git history, `pip-audit` and `npm audit`, lockfiles committed, scripts refuse remote databases for dev seed and bulk. | audits clean or risks accepted in writing; secret scan clean |
| QA-12 | G5 | Bug bash: 20 hostile or careless scenarios (email with spaces, double submit, reused link, 200 lookups, mod pages as a user, 5,000-character description, tampered cookies, expired claims). Failing test first for each bug that can be tested. | every critical and high bug closed or deferred with a reason |
| QA-13 | QA-07 | `docs/PRIVACY-CHECKLIST.md` per `13` §2: data inventory table (what, why, where, who can read, retention, deletion path), minimisation check, anonymise path, log hygiene, and the list of questions for a Malawian lawyer. | every table and column in the database appears in the inventory (script checks) |
| QA-14 | QA-06 .. QA-12 | Flake sweep: full suites run three times in a row; fix or quarantine with a task ID. | three consecutive green runs on `main` |

Gate G6: see `02` §4.

---

## Wave 7 · Deploy and release

Entry: G6 passed and owner steps S-11 to S-19 done.

| ID | Needs | Build | Done when |
|---|---|---|---|
| QA-15 | G6 | Re-read every vendor page listed in `16` §11, update dated numbers in `06` §3, note changes in `docs/decisions.md`. Confirm D8 with today's date. | `docs/decisions.md` has D8 decided |
| QA-16 | QA-15 | Production-like database on Neon: apply migrations with `dbtool apply --remote`; load only `db/seed/demo_seed.sql` (small synthetic set, HMAC from the production key at deploy time, never committed). Guard prevents dev seed and bulk against remote. | counts correct from `psql`; guard test exists |
| QA-17 | QA-16 | Production configuration on Render and Vercel: environment variables per `06` §4 with `ENV=demo` and `APP_ENV=demo`, cookie `Secure` verified, trusted-proxy secret verified (spoofed header ignored on the live API), HTTPS verified, demo notice visible. `docs/DEPLOY.md`: architecture, env table, deploy steps, rollback, restore, rotate a secret, where logs are. | live URL works end to end with synthetic data |
| QA-18 | QA-17 | `scripts/smoke.py`: health, one lookup per status, register and login, one report, cookie flags check; exits non-zero on failure. | green against the live URL |
| QA-19 | QA-17 | Backup drill: `pg_dump` from Neon, restore into a scratch database, row counts compared. | drill documented with timings |
| QA-20 | QA-17 | Rollback drill: deploy a deliberately broken revision, roll back with the documented steps. | documented and repeated once |
| QA-21 | QA-17 | Demo accounts (pre-verified, synthetic) created by a script; demo script timing run; cold start behaviour measured and written in the demo notes (open `/api/v1/health` two minutes before any demo). | accounts work on the live site |
| QA-22 | QA-18, QA-19, QA-20 | Release checklist `13` §7, changelog, tag `v0.1.0`. | all items ticked or logged |

Gate G7: see `02` §4.

---

## Wave 8 · Handover and final release

Entry: G7 passed. The owner needs to run, explain and defend the system; this wave exists for that.

| ID | Needs | Build | Done when |
|---|---|---|---|
| ARC-13 | G7 | Documentation set written from the code and `docs/decisions.md`: `README.md` (what it is, how to run each layer, how to test), `docs/ARCHITECTURE.md` (layers, request path, BFF diagram, decisions), `docs/RUNBOOK.md` (outline in `13` §8), final `docs/SECURITY.md`, `docs/CONTRIBUTING.md`. Followed on a clean clone by an agent that has not seen the repo. | the clean-clone run succeeds with no step added by hand |
| ARC-14 | ARC-13 | `docs/walkthrough/`: for each of six flows (lookup, report to HIGH_RISK, login with refresh, appeal, moderator decision, merchant verification) a numbered trace naming every file and function touched, in order, with the SQL involved; a one-page "how the status is computed" explainer; the 15 hardest questions the project invites (why HMAC, why SKIP LOCKED, what stops brigading, why BFF cookies, how a status is recomputed, what happens on refresh-token replay, legal risks, why not asyncpg, what was cut and why, and others) each with a three-line answer taken from the real code. | every file named exists; every question's answer cites a file and line |
| ARC-15 | QA-21 | Demo script (5 minutes: problem, a lookup, a report flipping a number, an appeal, the moderator view, architecture) with exact seeded accounts and numbers, timed twice on the live site. | both runs under five minutes |
| ARC-16 | G7, owner opens it | Stretch Q1 (one of: impersonation brand directory, or B2B API key plus bulk check). Contract change first, then migration 015, then code, then tests including abuse cases. Optional. | if opened: full DB, backend, frontend and abuse tests; else logged as cut |
| ARC-17 | ARC-13, ARC-14, ARC-15 | Final release checklist, tag `v1.0.0`. | `scripts/gate.py 8` passes |

Gate G8: see `02` §4.

---

## Task count and critical path

| Lane | Tasks |
|---|---|
| ARC | 17 (ARC-01 to ARC-17; ARC-11 to ARC-14 appear in waves 2 to 8) |
| DB | 19 |
| BP | 6 |
| BC | 12 |
| BA | 6 |
| BM | 5 |
| FP | 9 |
| FC | 6 |
| FA | 6 |
| QA | 22 |

`02-ROADMAP.md` §3 shows the critical path and what can run beside it.
