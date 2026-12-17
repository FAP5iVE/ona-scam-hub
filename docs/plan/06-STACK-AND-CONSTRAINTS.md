# 06 · Stack, platforms and constraints (the register)

This is the single list of what the project uses and what it must never do. Every item has an ID. The owner's setup guide (`OWNER-SETUP-GUIDE.md`) uses the same IDs, so "ENV-04" means the same thing in both files. Agents cite IDs in local review records when a choice depends on one.

Source of the facts: `16-PLATFORMS.md` (read 30 Nov 2026) and `02` §13 of the original pack. Where this file adds a default that the original left open, it says so and the choice is also in `07-DECISIONS-DELTA.md`.

## 1. Constraints (CON)

| ID | Constraint | Why | Enforced by |
|---|---|---|---|
| CON-01 | Stack is locked as in section 2. Anything else needs a dependency request (`01` §6). | Owner's choice; scope control | `scripts/guards.py` compares manifests to `docs/DEPENDENCIES.md` |
| CON-02 | PostgreSQL with raw SQL. `psycopg` v3 only. No ORM, no asyncpg, no Alembic. Named parameters `%(name)s`. | S2 | guard: forbidden imports; guard: no string-built SQL |
| CON-03 | Total running cost is zero. Free tiers only, no payment card entered by an agent. | Owner is in Malawi; X7 | owner setup; vendors listed in section 3 |
| CON-04 | Synthetic data only, in code, tests, seeds, logs, screenshots and the deployed system. | S3 legal exposure | guard: phone patterns outside the declared synthetic block fail the local guard |
| CON-05 | No SMS provider. OTP goes through the `OtpSender` interface; only a console sender exists. | S4 | test: console sender refuses when `ENV=prod` |
| CON-06 | Authentication is built in-house (argon2-cffi, PyJWT, `secrets`). No auth vendor. | D10 | guard: no auth SDKs in manifests |
| CON-07 | No file storage in MUST or SHOULD scope. Evidence upload (COULD) sits behind an `EvidenceStorage` interface. | D11 | review |
| CON-08 | Frontend uses no UI kit, no CSS-in-JS, no chart library, no state library, no form library. | `09` §1 | guard + dependency allow-list |
| CON-09 | The browser only talks to the Next.js origin. No token is ever visible to JavaScript, `localStorage`, a URL or a log. | A1, `09` §2 | E2E test reads storage and `document.cookie` |
| CON-10 | Lookups are `POST`. An identifier never appears in a URL, a query key that is logged, or a log line. | `03` §9.4 | E2E network scan; log-leak test |
| CON-11 | Migrations are forward-only numbered SQL files. After the first deployment only additive migrations. | `04` §1 | `dbtool` refuses edits to applied migrations (hash check) |
| CON-12 | Python 3.12 is pinned for backend, CI and Render. Do not use 3.13 or 3.14 features. | Risk V3: wheels and host support unverified for 3.14 | `.python-version`, CI matrix of one |
| CON-13 | PostgreSQL 18 locally, in CI and on Neon. Extensions `pgcrypto` and `pg_trgm` only. | `16` §3 | `dbtool` checks `server_version_num` |
| CON-14 | The 1M-row bulk data never leaves a local or scratch database and never runs in CI or tests. | Neon 1 GB limit | `dbtool` refuses bulk on remote URLs |
| CON-15 | Free hosts sleep. The API takes about a minute to wake and the database wakes after 5 idle minutes. No keep-alive pings. | `16` §6 | UI has a "waking up" state; BFF timeout longer than wake time |
| CON-16 | Secrets live only in `.env` (git-ignored), host dashboards and GitHub secrets. Never in the repo, an agent prompt, a review record or a log. | Security | local secret scan |
| CON-17 | Nothing secret is prefixed `NEXT_PUBLIC_`. | Next.js exposes those to the browser | guard |
| CON-18 | The deployed demo shows a visible "synthetic data" notice. | CON-04 honesty to visitors | E2E test |
| CON-19 | Public wording is pinned. Strings come from `shared/public-copy.json`, nowhere else. | `03` §4 | copy tests on both sides |
| CON-20 | Platform terms may change. Numbers in this register are dated 30 Nov 2026 and are re-read before deployment (task `QA-15`). | `16` §10 | owner + QA lane |
| CON-21 | The coordinator assigns distinct, dependency-ready tasks to concurrent agents. Give concurrent writers isolated local task branches and worktrees; use an independent agent for review. Only the coordinator integrates checked work locally. | Local agent workflow | `01` §0, `04` §4, `08` |

## 2. Tools and libraries

### 2.1 Owner's computer and agent workspaces (ENV)

| ID | Tool | Version rule | Used for |
|---|---|---|---|
| ENV-01 | Git | current | source control |
| ENV-02 | Python | **3.12.x** (the owner's 3.14.6 may stay installed; the project venv uses 3.12) | backend, `scripts/*.py`, `dbtool` |
| ENV-03 | Node.js | LTS 24.x | frontend, mock API, Playwright |
| ENV-04 | PostgreSQL server + `psql` | **18.x**, with contrib (`pgcrypto`, `pg_trgm`). Versions 16 and newer are accepted for development; run release checks on 18 to match Neon (DX-15) | local dev, tests, scratch databases |
| ENV-05 | GitHub CLI `gh` | not required for local builds | only for future explicitly authorised remote work |
| ENV-06 | VS Code | current | editing |
| ENV-07 | Local agent runner | a coordinator able to assign workers and collect their results, or owner-started agent workers using `08` | building, independent review and integration |
| ENV-08 | A browser | Chromium via Playwright (installed by the frontend lane) | E2E, axe, screenshots |

An agent running database tests needs its own writable local database pair or PostgreSQL instance. If isolation is unavailable, serialise database-mutating checks. Never rebuild against Neon (CON-14).

### 2.2 Backend dependencies (pinned in `backend/requirements.txt` and `requirements-dev.txt`)

Runtime: `fastapi`, `uvicorn[standard]`, `pydantic` v2, `pydantic-settings`, `psycopg[binary,pool]`, `PyJWT`, `argon2-cffi`, `python-multipart`.
Test and tooling (the original marked these "ask first"; decided here, see delta DX-1): `pytest`, `pytest-asyncio`, `httpx`, `pytest-cov`, `ruff` (lint and format), `mypy`, `pip-audit`, `openapi-spec-validator`, `PyYAML`.

### 2.3 Frontend dependencies (pinned exactly in `package.json`, lockfile committed)

Runtime: `next` (App Router), `react`, `react-dom`, `typescript` (strict), `@tanstack/react-query`, `zod`, `tailwindcss`, `server-only`.
Test and tooling (A3 resolved, delta DX-2): `vitest`, `@testing-library/react`, `@testing-library/user-event`, `jsdom`, `@playwright/test`, `@axe-core/playwright`, `eslint` with the `create-next-app` config, `prettier`.

At scaffold time the lane records the exact installed versions and the doc URL for each in `docs/VERSIONS.md`. Next.js, Tailwind, Zod and TanStack Query changed APIs between majors; agents read the docs for the installed version, not memory.

### 2.4 Database

PostgreSQL 18, raw SQL migrations `db/migrations/NNN_name.sql`, extensions `pgcrypto` (HMAC in seeds and parity tests only) and `pg_trgm`. On a dedicated instance the standard names are `ona_dev` and `ona_test`. On a shared instance, assign unique database names and URLs per active agent.

## 3. Platforms and accounts (ACC)

| ID | Account | Role in the project | Needed from | Fallback |
|---|---|---|---|---|
| ACC-01 | GitHub (repo `FAP5iVE/ona-scam-hub`) | future remote hosting only; local Git is sufficient for agent work | only when remote work is authorised | local repository |
| ACC-02 | Neon Free | production-like PostgreSQL 18 | wave 1 (extension check), wave 7 (deploy) | Supabase Free (ACC-05) |
| ACC-03 | Render Free web service | FastAPI host | wave 3 (skeleton deploy), wave 7 | SnapDeploy (unverified) |
| ACC-04 | Vercel Hobby | Next.js host and BFF | wave 2 (skeleton deploy), wave 7 | none researched |
| ACC-05 | Supabase Free | database fallback only | only if ACC-02 fails | none |
| ACC-06 | Cloudflare R2 | evidence storage, only if the COULD feature is built | wave 8, optional | local-folder storage in dev only |

Facts that shape the code (from `16`, dated 30 Nov 2026, re-read in `QA-15`):
- Neon Free: autosuspend after 5 idle minutes (cannot be disabled), 1 GB storage, 6 h restore window. The pool must survive a cold database.
- Render Free: sleeps after 15 idle minutes, about a minute to wake, 750 instance hours per month, outbound SMTP ports blocked, disk wiped on redeploy. Render's own page says not to use free services for production; this is a synthetic demo.
- Vercel Hobby: personal, non-commercial use; function duration up to 300 s; logs kept for 1 hour.
- Whether any sign-up asks for a payment card from Malawi is unconfirmed (V1). The owner answers it during setup.

## 4. Environment variables (KEY)

| ID | Name | Used by | Secret | Dev | Test | Demo / prod host |
|---|---|---|---|---|---|---|
| KEY-01 | `DATABASE_URL` | backend, `dbtool` | yes | local `ona_dev` | – | Neon direct string, set on Render |
| KEY-02 | `TEST_DATABASE_URL` | backend tests | no | local `ona_test` | local or CI service | – |
| KEY-03 | `IDENTIFIER_HMAC_KEY` | backend, seed | yes | dev value | test value | unique strong value, Render |
| KEY-04 | `JWT_SECRET` | backend | yes | dev value | test value | unique strong value, Render |
| KEY-05 | `PROXY_SHARED_SECRET` | backend and frontend server | yes | dev value | test value | same value on Render and Vercel |
| KEY-06 | `ENV` (`dev`, `test`, `demo`, `prod`) | backend | no | dev | test | `demo` for the synthetic deployment |
| KEY-07 | `LOG_LEVEL` | backend | no | DEBUG | WARNING | INFO |
| KEY-08 | `OTP_SENDER` (`console`) | backend | no | console | console | console |
| KEY-09 | `ACCESS_TOKEN_TTL_MINUTES` | backend, BFF | no | 15 | 15 | 15 |
| KEY-10 | `REFRESH_TOKEN_TTL_DAYS` | backend, BFF | no | 14 | 14 | 14 |
| KEY-11 | `CORS_ORIGINS` | backend | no | empty or `http://localhost:3000` | empty | empty |
| KEY-12 | `API_BASE_URL` | frontend server only | no | `http://localhost:8000` | mock URL | Render URL, set on Vercel |
| KEY-13 | `NEXT_PUBLIC_SITE_URL` | frontend | no | `http://localhost:3000` | – | Vercel URL |
| KEY-14 | `APP_ENV` | frontend | no | dev | test | demo |
| KEY-15 | `DB_POOL_MAX` (optional, default 5) | backend | no | 5 | 5 | 5 |
| KEY-16 | `REMOTE_DATABASE_URL` | `dbtool --remote` only, read from a separate git-ignored file `.env.remote`, never from `.env` | yes | – | – | Neon direct string, kept on the owner's machine so a normal `.env` can never aim a rebuild at Neon |

`.env.example` at the repo root lists every key with a blank value and a one-line comment. `config.py` fails at start with a clear message when a required key is missing.

## 5. What is not in the project

Redis, Celery, Docker as a requirement, Kubernetes, GraphQL, microservices, a message queue, a CDN, analytics or tracking scripts, web fonts, icon libraries, animation libraries, an email provider (undecided, Q3), a custom domain. If an agent thinks one is needed, that is a change request, not a choice.
