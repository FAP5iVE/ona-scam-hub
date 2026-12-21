# 13 · Quality, security and deployment

This is the owner-authorized replacement for the missing original (CR-001). It restates surviving decisions, task cards and gate requirements. The coverage floors in §3 are a new baseline, not recovered figures. [Product rules](03-PRODUCT-RULES.md) and the [HTTP contract](07-API-CONTRACT.md) govern behavior; a gate can require more evidence than this checklist.

## 1. Privacy and security boundaries

- Use only synthetic records in source, CI, local fixtures, screenshots and the demo. Use `example.test` for email and host fixtures. A placeholder pattern is not proof that a complete phone number is unassigned: follow the approved phone rules and use the console sender or a test double, never a network sender. Real-data operation remains out of scope pending legal review and a separate launch decision.
- Keep raw identifiers, full payloads, descriptions, authentication material, addresses and connection credentials out of logs and response diagnostics. Public responses have strict schemas and only contract-authorized fields; only `HIGH_RISK` carries dates, tags or counts. No lookup identifier in a URL, query key, analytics event, browser storage or trace. Do not render user HTML.
- Use a unique request ID, structured logs and safe generic unexpected-error responses. Debug logs follow the same privacy constraints. The single exception is the dedicated console OTP logger defined by DX-7: enable only for synthetic flows in `dev`, `test` or `demo`, not in `prod`; omit phone and all other input. Never enable the exception for general application logging.
- BFF tokens remain in HTTP-only cookies and are not exposed to browser code. Use the cookie attributes and proxy behavior in the frontend spec. Verify incoming requests from the configured BFF using the shared secret in constant time; reject untrusted forwarded values or fall back to the immediate peer as appropriate. The normal CORS allow-list is empty. Configure no public secrets, and do not rely on the UI for authorization.
- Keep role checks and ownership checks at the server boundary for every protected action. Passwords use Argon2 defaults until the measured review in QA-06, tokens and OTPs use standard library primitives and safe secret storage, and refresh rotation and rate limiting follow the decisions and API contract. Password and OTP responses do not identify real accounts. Audit rows record necessary changes without raw private values, and do not substitute for database authorization or explicit constraints.
- Maintain CSP, no framing, a restrictive referrer policy, no MIME sniffing, and the permissions restrictions needed by the frontend. Check them on both the BFF and public pages as applicable. Do not log a secret even on a failing test. Credentials live in local ignored env files or platform secret stores and are passed to services by the owner rather than put into code, fixture files or review transcripts.

## 2. Checks and evidence

Run the lane checks, then the applicable combined checks for the exact candidate. `scripts/local_checks.py` is the local runner; ARC-09 makes `scripts/check` and `scripts/gate.py` the integrated entry points. Check pinned dependencies, repository guards and leaks, contract/fixture agreement, application formatting and types, unit and integration suites, and a mobile keyboard walkthrough for user-facing changes. Record command, version, result and candidate ID. Missing package or platform evidence is blocked, not passed. An empty scaffold skip must only mean there is nothing to check in that lane.

Database tests use a disposable database isolated from other workers, with forward migrations, SQL assertions and teardown limited to that database. Verify connection isolation and the rollback and concurrency behavior that the task card calls for. Keep bulk seeds local; do not run them in CI, app test suites or against Neon. Check role and field exclusions, log redaction and failure responses with synthetic unit and integration inputs. Tests must not send OTPs, call an unapproved remote host or touch a user's data.

Use fixture-based frontend testing before the integrated API exists. At G5 rerun the required Playwright journeys against the actual test backend and an isolated database, not only against a mock. Use Chromium and axe checks in the browser, keyboard-only navigation at 360 px and 1024 px, and test accessibility with text labels, not only color. Capture no private test data in screenshots or Playwright traces.

## 3. Validation and coverage

Measure branch coverage for backend `app/` and authored frontend `src/` modules, from executable tests rather than from fixture parsing alone. At G1 report both line and branch coverage for all code then implemented. Starting with G2, the baseline is **80% statement / 70% branch coverage** per deployed tier for implemented code, and **90% statement / 85% branch coverage** for backend rule, authorization, normalization and privacy shaping modules and frontend credential/session proxy modules. Round display only; gate comparisons use the raw calculation. Generated outputs, test code and empty package markers are excluded; uncovered handwritten code is not. Do not lower a passing coverage floor to merge a change.

Coverage is not a substitute for direct assertions. Every new public function, endpoint, repository method and service method needs a success case and a documented failure-or-denial case, including a safe failure path for settings and logging. Where a task depends on independent reports, audit, transaction isolation, concurrency, or role/ownership boundaries, test those behaviors explicitly against the relevant layer. In Wave 1 the BP-01 health response and its lack of database dependency, safe startup on missing configuration, and one parseable log line are mandatory irrespective of the measured percentage.

## 4. Performance and security review

Use the dated budgets and required commands in [roadmap §4](../plan/02-ROADMAP.md#4-gates) and the exact QA cards in the [implementation plan](../plan/03-IMPLEMENTATION-PLAN.md). Measure warm and cold server behavior separately; say when a remote host, browser, database, seed size or command differed. Use an isolated synthetic dataset for latency, database plans and dependency/runtime checks. Report the percentiles, environment, scenario, sample count, exceptions and any skipped paths; a check without evidence is not green. Do not run broad scans against third-party services or deploy from the review lane.

## 5. Deployment policy

Deploy the synthetic demo only, after the owner authorizes the named deployment. The plan uses Vercel Hobby for Next.js/BFF, Render Free for FastAPI, and Neon Free for PostgreSQL; recheck plan terms, supported runtime versions, region, capacity and cold starts before using them. Do not add a payment card, hosted secret, or paid substitute as an agent-side workaround. Follow the pins in the stack register (Python 3.12, Node 24, PostgreSQL 18 at release), and use free-tier terms only for a permitted noncommercial demo.

Set `ENV=demo` and `APP_ENV=demo` and show the synthetic notice. Limit browser communication to the BFF; provision only the environment keys listed for that host, keep the proxy secrets matched on the two servers and use placeholders in written evidence. Apply additive migrations in order with the explicit remote migration path, verify migration hashes and insert only the small demo seed. Never run `rebuild`, `drop` or the bulk seed against a remote database. Confirm connectivity, TLS, backend health, BFF health, CSP, one harmless synthetic public lookup, and one preverified synthetic account workflow. No scheduled keepalive. An optional storage service is not part of the release until approved.

## 6. Failure and rollback

When a deployment is unhealthy, stop further changes and record the affected version, health/readiness symptoms and safe request IDs. Restore a compatible application release or deploy a forward corrective migration; never edit an applied migration. Backups and recovery use the provider's actual tested retention and the procedure in `docs/RUNBOOK.md`; do not assume an untested restore works. Verify release/schema compatibility, smoke and synthetic-only status after recovery. Rotate a credential if exposure is suspected; do not paste it into the incident record.

## 7. Release checklist

- Record the exact code, contract version, schema version and dependency report; all required checks passed on the integration candidate or are explicitly blocked with a recorded operational decision.
- Confirm deployment authorization, no paid plan, synthetic fixture policy, demo notice, environment isolation, headers, and no unreviewed data collection. Review missing or newly introduced access privileges.
- Check deployed health, BFF trust, required browser journeys, configured rollback and a repeated rollback rehearsal. Record cold-start evidence and the demo smoke run. Follow QA-22 for changelog and release tag; do not tag a blocked gate.

## 8. Runbook outline

Describe local and deployed startup, environment key ownership without values, first boot and health checks, cold start diagnosis, test data/restore, migrations and rollback, credential rotation, incident triage, and the authorization contact. Include tested commands, dates, expected results and which operations require the owner. An unfamiliar operator should be able to follow the safe local path on a clean clone.
