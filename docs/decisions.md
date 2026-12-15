# Decisions

Every decision that changes how the project is built is a row here. The owner can overrule any row by editing it and merging; chats treat a merged row as final. A decision that needs more than a row uses the entry template at the end.

The rows below come from `docs/plan/07-DECISIONS-DELTA.md` and from wave 0 work. The original decisions file `12` is not in the repository (CR-001). Its rows are not reproduced here; the IDs that `07` refers to (A1 to A6, B2, D4, D7, D10 to D13, Q1, Q3, S2 to S4, V3, X3 to X7) appear only as far as `07` quotes them. When `12` is supplied, its rows are merged into the first table unchanged.

## 1. Decisions for the chat build

| ID | Decision | Replaces or settles | Why |
|---|---|---|---|
| X8 | Chats write all code, SQL, tests and documents. The learner-tutor boundary is withdrawn. | X4 teaching half, B2, the Tutor Rule (`02` §3) | Stated by the owner on 10 Dec 2026 |
| X9 | Work is planned by dependency and gated by automated checks, not by dates and exams. | `01`, `05`, `08`, `10`, `11` day blocks; exam gates | Lets lanes run in parallel |
| X10 | Contract-first: `contracts/openapi.v1.yaml` and fixtures exist before backend and frontend code; the frontend builds against a mock and is proven against the real API at wave 5. | the order "backend then frontend" in `01` §4 | Same quality bar, no idle lane. The rule "a screen is done only after it passes against the real endpoint" is kept as gate G5 |
| X11 | Two-person model (D12, D13) is replaced by lanes and a single owner with a single deployment. | D12, D13, `15` | The second person is no longer the unit of work |
| DX-1 | Backend tooling adopted: ruff, mypy (`disallow_untyped_defs` on `app/`), pytest-cov, pip-audit, openapi-spec-validator, PyYAML. | the "ask first" list in `06` §1 and `02` §13 | Chats need machine-checkable quality; each tool is dev-only |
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
| DX-16 | Chats run as separate cloud sessions. Each author resolves its own conflicts by rebasing its own branch; GitHub auto-merge performs merges after an independent review comment and label; a `review-gate` check enforces them; tasks are claimed by branch and draft PR. | the earlier single-machine worktree model | Owner's stated setup, 10 Dec 2026 |
| DX-17 | Chats are separate sessions in different cloud accounts. Each works alone, one task at a time; subagents, helper agents, in-chat parallel work and git worktrees are banned (CON-21). The plan documents live in the repository, put there once at S-6, and chats read them from `docs/plan/` and `docs/spec/`; nothing is re-uploaded. Each chat is started with a short message from `08` §0. | earlier wording that called them agents and allowed worktrees (`04` §4.1 before this change) | Owner's clarification, 10 Dec 2026 |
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

The files and facts that the plan mentions but nobody supplied, and what each blocks, are listed in `docs/plan/07-DECISIONS-DELTA.md` §3. The owner inputs I-1 to I-5 are in §4 of the same file. The missing original specs and the original `12` are in `docs/change-requests/CR-001-missing-original-specs.md`.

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
