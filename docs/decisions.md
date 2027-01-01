# Decisions

Every decision that changes how the project is built is a row here. The owner can overrule any row by editing it and merging; agents treat a merged row as final. A decision that needs more than a row uses the entry template at the end.

The rows below come from `docs/plan/07-DECISIONS-DELTA.md` and Wave 0 work. This is the successor to missing original `12` under CR-001. Historical IDs appear only to the extent that surviving sources record them. New decisions are distinguished from recovered constraints.

## 1. Decisions for the agent build

| ID | Decision | Replaces or settles | Why |
|---|---|---|---|
| X8 | Agents write all code, SQL, tests and documents. The learner-tutor boundary is withdrawn. | X4 teaching half, B2, the Tutor Rule (`02` §3) | Stated by the owner on 10 Dec 2026 |
| X9 | Work is planned by dependency and gated by automated checks, not by dates and exams. | `01`, `05`, `08`, `10`, `11` day blocks; exam gates | Lets lanes run in parallel |
| X10 | Contract-first: `contracts/openapi.v1.yaml` and fixtures exist before backend and frontend code; the frontend builds against a mock and is proven against the real API at wave 5. | the order "backend then frontend" in `01` §4 | Same quality bar, no idle lane. The rule "a screen is done only after it passes against the real endpoint" is kept as gate G5 |
| X11 | Two-person model (D12, D13) is replaced by lanes and a single owner with a single deployment. | D12, D13, `15` | The second person is no longer the unit of work |
| DX-1 | Backend tooling adopted: ruff, mypy (`disallow_untyped_defs` on `app/`), pytest-cov, pip-audit, openapi-spec-validator, PyYAML. | the "ask first" list in `06` §1 and `02` §13 | Agents need machine-checkable quality; each tool is dev-only |
| DX-2 | Frontend tooling adopted: Vitest, Testing Library, Playwright, axe, ESLint, Prettier, `server-only`. | A3 | Matches the provisional default |
| DX-3 | Test isolation by truncating data tables between tests, keeping reference tables. Concurrency tests commit for real. | A4 | Rolled-back transactions cannot test claims, double submits or audit triggers across connections |
| DX-4 | No dark mode in v1. | open in `09` | Keeps the token set and contrast checks small |
| DX-5 | Primary keys are `bigint GENERATED ALWAYS AS IDENTITY`; uuid and composite exceptions as in `04` §1. Seeds use natural keys, not explicit ids. | "identity or SERIAL" in `04` §1 | Identity is the standard column type and cannot be inserted over by accident |
| DX-6 | The API trusts a forwarded client address only when the request carries `X-Proxy-Auth` equal to `PROXY_SHARED_SECRET`. New env key KEY-05 on Render and Vercel. | A6 | Vercel's egress addresses are not fixed, so an address allow-list cannot work |
| DX-7 | The console OTP sender is active when `ENV` is `dev`, `test` or `demo`, and refuses in `prod`. The deployed synthetic system runs `ENV=demo`. It prints through a dedicated logger line that the leak test permits only in those environments and only for synthetic numbers. | resolves `13` §1 (no OTP in logs, console sender refuses outside dev) versus `13` §5 and `16` §4 (live demo shows the code in the log) | Both statements cannot hold; this keeps the rule strict everywhere except the labelled demo |
| DX-8 | Rate-limit starting values (fixed window, counters table): lookup 20 per minute per IP and 200 per hour per account; login 5 per 15 minutes per phone plus IP and 20 per 15 minutes per IP; OTP request 3 per 10 minutes per phone and 10 per hour per IP; register 5 per hour per IP; report submit 10 per hour per account; reads 120 per minute per IP. Tuned in QA-08 with evidence. | open in `06` §3 | Needs numbers to build and test; documented in `docs/SECURITY.md` |
| DX-9 | Moderator claims expire after 15 minutes. Access token 15 minutes, refresh token 14 days. Argon2 parameters are the library defaults unless QA-06 shows a reason to change them. | "pick and log" in `06` §3 and `07` §7 | Needs values to build and test |
| DX-10 | Python 3.12 for backend, CI and Render, even though the owner's machine has 3.14.6. | A5, V3 | A pinned, widely available version removes the wheel and host risk |
| DX-11 | The database tool is one cross-platform Python script (`scripts/dbtool.py`) driving `psql`; `rebuild_dev.ps1` is a thin wrapper. | `rebuild_dev.ps1`, `apply.ps1`, the bash twin planned for 28 Jan | One implementation tested in CI instead of two copies |
| DX-12 | The ERD is generated as Mermaid (`docs/erd/erd-v1.md`) from the live schema instead of drawn by hand as SVG. | `04` §11 `erd-v1.svg` | Stays accurate because it is generated |
| DX-13 | `/_kit` (component showcase) stays as a dev-only route, returning 404 unless `APP_ENV=dev`, instead of being deleted. | `10` Sun 10 Jan note | Reviewers need to see every component state; the 404 in other environments is tested |
| DX-14 | The deployed demo shows a visible synthetic-data notice (`APP_ENV=demo`). | adds to CON-04 | Visitors must not mistake demo data for real reports |
| DX-15 | Local and sandbox databases may be PostgreSQL 16 or newer; CI and Neon run 18, and CI is the authority. No SQL feature newer than 16 is used. `dbtool` warns on a version below 18 and refuses below 16. | CON-13, ENV-04 | Cloud sandboxes (checked: Ubuntu 24.04 with PostgreSQL 16) may not be able to install 18 |
| DX-16 | Superseded by DX-25: the earlier workflow used separate cloud accounts and remote review. | historical | 10 Dec 2026 |
| DX-17 | Superseded by DX-25: the earlier workflow prohibited delegation and worktrees. | historical | 10 Dec 2026 |
| DX-25 | The coordinator assigns independent ready tasks to concurrent agents. Use local branches and worktrees for isolated writers, independent review, and local integration only after checks pass. No remote Git operation is required or authorized by a task assignment. | DX-16, DX-17 and the original execution model of CON-21; no change to product scope | Owner direction, 17 Dec 2026 |
| D4 | Resolved: option (c), HMAC `lookup_key` plus restricted raw value. | open in `12` | Already written into `03` and `04` |
| D7 | Default adopted unless the owner changes it before G0: tag-first reviews, rating 1 to 5, optional comment up to 280 characters moderated, one review per reviewer per merchant, no self-review, one merchant reply per review. | provisional in `12` | Migration 009 depends on it |
| Q3 | Default adopted: OTP codes appear in the API log for the demo, plus pre-verified synthetic demo accounts. No email provider. | open in `12` | Keeps the cost at zero and the scope small |
| Q1 | Stretch feature is not chosen yet. The owner decides at G4. | open in `12` | ARC-16 stays closed until then |

## 2. Conflicts found in the original pack and how the plan settles them

| Conflict | Settlement |
|---|---|
| `06` says no `print`; the console OTP sender must print to the console | The sender writes through a named logger (DX-7). `print(` stays banned by a guard. |
| `13` §1 says the console sender refuses outside dev; `13` §5 lists `console` in prod | Environments are `dev`, `test`, `demo`, `prod`. The sender is allowed in the first three. `prod` is reserved for real use after legal review and has no OTP sender configured. |
| `04` §3.9 says the audit trigger reads session settings set "with `SET LOCAL`"; `SET LOCAL` does not accept bind parameters | Use `set_config(name, value, true)` with parameters (BP-02). Same effect, transaction-scoped. |
| `16` §2 says `config.py` keys do not include a proxy secret; A6 asks for a trusted proxy | DX-6 adds `PROXY_SHARED_SECRET`. |
| `06` §1 allows "3.14.6 if every dependency installs" | DX-10 pins 3.12. |
| `12` says Render and Neon each person deploys their own copy | X11: one owner, one deployment. |
| `04` §11 requires `docs/erd/erd-v1.svg` | DX-12 generates Mermaid. |
| `09` §3 names `middleware.ts` while noting Next.js 16 renamed it `proxy.ts` | FA-02 uses whichever name the installed version requires and records it in `docs/VERSIONS.md`. |

## 3. Decisions taken in wave 0

| ID | Decision | Why |
|---|---|---|
| DX-18 | ARC-01 did not create `archive/`. The task says to move early drafts there, but the repository held only the empty folder skeleton, so there was nothing to move. | An empty folder adds noise to a fresh clone. Create it when a draft appears. |
| DX-19 | The decisions file is `docs/decisions.md` in lower case, as in the ARC-02 card and the layout in `04` §2. `01` §4 writes `docs/DECISIONS.md`. | Two places against one; the card is the task's own text. Case matters on Linux CI. |
| DX-20 | `docs/spec/SPEC-HASHES.txt` uses the `sha256sum` line format with `#` comment lines, so `sha256sum -c` checks it directly and `scripts/guards.py` can read it with a few lines of Python. | One format, no custom parser. Until the specs arrive the file lists them as pending (CR-001). |
| DX-21 | ARC-02 is delivered in two steps. The parts that do not need the original specs carry `Refs: ARC-02`. Only the follow-up that adds the specs and hashes carries `Task: ARC-02`. | Task status is read from the `Task:` trailer (`01` §3), so a partial task must not look done. |
| DX-22 | `scripts/doctor.py` uses only the standard library, so it runs before anything is installed. It requires KEY-01 to KEY-10 to be set and non-empty. KEY-12 to KEY-14 become required once `frontend/package.json` exists. KEY-11 and KEY-15 are optional. A key counts as set when it is in `.env` or in the process environment. | Wave 0 has no frontend, and CI supplies keys as environment variables rather than a file. |
| DX-23 | The doctor creates its scratch database only when `DATABASE_URL` names this machine (localhost, a loopback address or a socket directory) and refuses any other host. A server older than 18 gives a warning and older than 16 fails. | CON-14 and DX-15. A rebuild or scratch database must never reach Neon. |
| DX-24 | `.env.example` lists every key from `06` §4 with a blank value and one comment line each, with the usual dev, test and host values written in the comment. KEY-16 appears only as a comment, because `dbtool --remote` reads it from `.env.remote` and never from `.env`. | The card asks for blank values; a key listed with a value would invite committing real ones. |

## 4. Missing items and owner inputs

The [decisions delta](plan/07-DECISIONS-DELTA.md) lists historical gaps and owner inputs. The [replacement resolution](change-requests/CR-001-missing-original-specs.md) supersedes the original-import dependency. The owner confirmed [I-1](decisions/phone-rules.md) for synthetic development only. I-2 keeps the D7 default and I-3 defers licensing; neither authorizes publication of real data.

| ID | New baseline decision | Reason |
| --- | --- | --- |
| R-01 | Use six labeled replacement specs and this decision register, with SHA-256 hashes of the new bytes. | Owner confirmed replacement; the originals remain unavailable. |
| R-02 | Use a non-routable phone simulation namespace and the [phone rules](decisions/phone-rules.md). Remove the previous allocated-range example from policy. | Test identifiers must not be mistaken for evidence about a real subscriber. |
| R-03 | Pin API shapes, lower-case role/type names, synthetic input behavior and error envelopes before building their callers. | The surviving plan provided behavior but not complete wire shapes. |

## 5. Entry template for new decisions

```
ID:
Decision:
Date:
Options considered:
Why:
Consequences:
Revisit when:
```

## 6. Stored identifier status (DB-13)

Store the status, active cycle, independent reporter count and hold for indexed reads. Recompute under the identifier row lock after relevant writes. Refresh an expired hold before using the stored projection as current. Account or policy changes can also leave a stored projection stale. Use the read-only derivation to locate drift without returning identifiers' private fields:

```sql
SELECT identifier.id
FROM public.identifiers AS identifier
CROSS JOIN LATERAL public.derive_identifier_status(identifier.id, statement_timestamp()) AS derived
WHERE (identifier.status, identifier.cycle, identifier.report_count, identifier.anomaly_hold)
    IS DISTINCT FROM (derived.status, derived.cycle, derived.report_count, derived.anomaly_hold);
```

BC-12 locks the identifier, marks the accepted appeal, supersedes the closed cycle's counting reports, clears the lock and sets `DELISTED` and its transition time in the same transaction. BC-07 locks the identifier and files the first admissible post-delisting report in `cycle + 1`. The recompute adopts that cycle once an eligible report exists. Reports from the closed cycle stay superseded. BC-07 also enforces verified ownership exclusion and the UTC daily filing cap before inserting, under its service transaction locks. The status function counts only eligible existing reports. DB-15 and BC-06 exercise the public projection and omit metadata below HIGH_RISK.

## W3-01 · Recent flags use the database mask

The feed queries `public.public_recent_flags`, which exposes HIGH_RISK rows and calls `public.mask_identifier` in PostgreSQL. The API maps these rows to the public Flag schema. It uses the database identifier ID only to break timestamp ties in descending order and build the operation-bound cursor. The public rows expose neither that ID nor the original input.

## D5 · Independence and anomaly policy (BC-10)

Date: 31 Dec 2026. Retain the settings from the replacement baseline: 3 independent reporters to reach HIGH_RISK, minimum age 24 hours at submission, a 10-minute rolling report window, accounts under 72 hours at submission counted as new, an anomaly hold triggered by 3 distinct new eligible reporters, and 10 submissions per reporter per UTC day. The seed updates the descriptions of these anomaly defaults without overriding owner-adjusted settings. PostgreSQL remains the only numeric policy implementation; the backend checks the permissible state transition for an explicit event under the identifier lock.

The synthetic cases in `db/tests/status_abuse.sql` cover a five-minute burst by three eligible new accounts (pending), a cohort created together below the minimum age (zero eligible reports, unknown), an older cohort created together (high risk under the existing policy), and duplicate counting submissions across UTC days (one independent count). Raising the anomaly threshold to 4 releases the three-report hold; raising the new-account age to 120 hours holds the older cohort. Both policy probes roll back. The 10-minute and 72-hour limits trade a short review hold for responsiveness; shared account creation time alone is not evidence of coordination. A cohort that waits until it ages out or is outside the rolling submission window is not held solely by this rule. Revisit at hardening with synthetic evidence; do not treat the thresholds as proof of wrongdoing or as a comprehensive anti-abuse system.

For BC-11 and BC-12, call `recompute_status(connection, id, event)` in the same transaction as the domain writes. Report decisions use `REPORT_DECIDED`, staff locking/unlocking use `STAFF_LOCKED`/`STAFF_UNLOCKED`, appeal creation uses `APPEAL_OPENED`, and appeal closure uses `APPEAL_ACCEPTED`, `APPEAL_REJECTED`, or `APPEAL_WITHDRAWN`. Only `APPEAL_ACCEPTED` permits entering DELISTED, and only after the appeal has been accepted and old counting reports superseded. The status service clears any lock, records DELISTED and invokes the SQL recompute. Other events validate the destination derived by PostgreSQL. All failures must roll back the calling transaction.

### Wave 4 scope cut · BM-05

31 Dec 2026: Owner confirmed the optional evidence-upload lane remains closed. The staff evidence endpoint returns the documented not-found response; storage, upload routes and UI are not in the Wave 4 core gate. Reopen only through an explicit scope decision.

### Wave 5 scope freeze and component preview · QA-05

1 Jan 2027. Keep the core scope and the `contract-v1.0` freeze accepted at G4. Wave 5 covers integration checks and fixes. Evidence upload and the other optional features stay closed until the owner approves a scope change.

Keep `/_kit` under DX-13 so reviewers can inspect component states locally. A production build served the “Component review” heading with HTTP 200 under `APP_ENV=dev`. The same build returned HTTP 404 without the preview heading under `test`, `demo`, `prod` and with `APP_ENV` unset.

| QA-03 failure | Resolution |
| --- | --- |
| axe could not run on protected pages opened by a single-page browser context. | The browser tests create a context that can open the additional pages axe needs. All route scans passed at 360 and 1,024 CSS pixels. |
| Concurrent fixture tests shared mock moderator claims. | The Wave 5 mock moderator has its own claims. Legacy moderator tests retain their shared claims and still check concurrent assignment. |
| The local PostgreSQL process stopped in an early run, and rapid browser groups exhausted the real read quota on the shared loopback address. | The team reran against a stable disposable PostgreSQL 18.7 server. Each browser group gets a freshly seeded database, and application rate limits remain in effect. |

QA-03 resolved the browser and fixture findings in the QA lane. [Browser and mock change](https://github.com/FAP5iVE/ona-scam-hub/commit/e5c5c711f4a53a6505d663cea3f0df790fdf2706)

The PostgreSQL shutdown and shared rate limit were local test environment findings. The reruns closed them. [Runner change](https://github.com/FAP5iVE/ona-scam-hub/commit/a08616f64f4d3e56a765ea03c1f161ecf76b2c57) · [Verification](qa/wave-5-integration.md#verification)

QA-04 found that an unreviewed merchant correctly returns `review_count: 0` and `average_rating: null`. The published success fixture describes a reviewed merchant, so the round-trip comparison uses a reviewed profile for that shape. All 50 responses across 43 operations matched the frozen statuses, Zod schemas and corresponding fixtures. The Wave 5 fix list is empty. [Round-trip evidence](ARCHITECTURE.md)
