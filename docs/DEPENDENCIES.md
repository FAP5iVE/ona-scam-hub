# Dependencies

The allow-list for every package the project installs (CON-01). `scripts/guards.py` compares the manifests (`scripts/requirements*.txt`, `backend/requirements*.txt`, `frontend/package.json`) with the Package column, so a package that is not listed here fails CI.

Adding a package is a request, not an edit (`docs/plan/01-AGENT-RULES.md` §6). Submit a local change to this file alone, recording the name, exact version, what it is for, why the standard library or a listed package is not enough, licence, and the audit result (`pip-audit` or `npm audit`). The owner approves it before local integration.

Seeded from `docs/plan/06-STACK-AND-CONSTRAINTS.md` §2. The exact version, the licence and the audit result are filled in by the task that pins the package: BP-01 for the backend, FP-01 for the frontend. Until then those cells say `at pin`.

## Backend runtime

On 22 Dec 2026, `pip-audit` 2.10.1 found no known vulnerabilities in the 83 packages listed by `pip freeze` after installing the runtime and tooling on Windows with Python 3.12.10. Each backend row marked `clean` refers to that scan.

| Package | Purpose | Version | Licence | Audit |
|---|---|---|---|---|
| `fastapi` | HTTP framework | 0.168.4 | MIT | clean |
| `uvicorn[standard]` | ASGI server | 0.58.0 | BSD-3-Clause | clean |
| `pydantic` | request and response models, v2 | 2.14.4 | MIT | clean |
| `pydantic-settings` | settings from the environment | 2.16.4 | MIT | clean |
| `psycopg[binary,pool]` | PostgreSQL driver, v3 only, with the connection pool | 3.3.10 | LGPL-3.0-only | clean |
| `PyJWT` | signed access tokens | 2.15.1 | MIT | clean |
| `argon2-cffi` | password and secret hashing | 25.1.0 | MIT | clean |
| `python-multipart` | form parsing required by FastAPI | 0.0.37 | Apache-2.0 | clean |

## Backend test and tooling

| Package | Purpose | Version | Licence | Audit |
|---|---|---|---|---|
| `pytest` | test runner | 9.2.0 | MIT | clean |
| `pytest-asyncio` | async tests | 1.5.0 | Apache-2.0 | clean |
| `httpx` | test client for the API | 0.29.0 | BSD-3-Clause | clean |
| `pytest-cov` | coverage | 7.1.0 | MIT | clean |
| `ruff` | lint and format | 0.17.8 | MIT | clean |
| `mypy` | type checking | 2.5.0 | MIT | clean |
| `pip-audit` | known-vulnerability scan | 2.10.1 | Apache-2.0 | clean |
| `openapi-spec-validator` | validates `contracts/openapi.v1.yaml` | 0.9.0 | Apache-2.0 | clean |
| `PyYAML` | reads the contract in scripts and tests | 6.0.5 | MIT | clean |

## Frontend runtime

| Package | Purpose | Version | Licence | Audit |
|---|---|---|---|---|
| `next` | framework, App Router | 16.5.3 | MIT | clean |
| `react` | UI library | 19.3.1 | MIT | clean |
| `react-dom` | UI library | 19.3.1 | MIT | clean |
| `typescript` | strict type checking | 6.0.3 | Apache-2.0 | clean |
| `@tanstack/react-query` | server state in client components | 5.108.9 | MIT | clean |
| `zod` | response and form schemas | 4.6.7 | MIT | clean |
| `tailwindcss` | styling with design tokens | 4.3.5 | MIT | clean |
| `server-only` | stops server code reaching the browser bundle | 0.0.1 | MIT | clean |

## Frontend test and tooling

| Package | Purpose | Version | Licence | Audit |
|---|---|---|---|---|
| `vitest` | unit tests | 5.1.2 | MIT | clean |
| `@testing-library/react` | component tests | 16.3.3 | MIT | clean |
| `@testing-library/user-event` | simulated input in component tests | 14.6.15 | MIT | clean |
| `jsdom` | DOM for Vitest | 31.3.0 | MIT | clean |
| `@playwright/test` | end-to-end tests | 1.66.1 | Apache-2.0 | clean |
| `@axe-core/playwright` | accessibility scans | 4.14.1 | MPL-2.0 | clean |
| `eslint` | lint, with the `create-next-app` config | 9.39.5 | MIT | clean |
| `prettier` | format check | 3.10.3 | MIT | clean |
| `@types/node` | Node.js declarations for the server and tests | 24.19.5 | MIT | clean |
| `@types/react` | React and JSX declarations | 19.3.4 | MIT | clean |
| `@types/react-dom` | React DOM declarations | 19.3.0 | MIT | clean |
| `@tailwindcss/postcss` | Tailwind CSS compiler for Next.js | 4.3.5 | MIT | clean |
| `eslint-config-next` | Next.js Core Web Vitals and TypeScript rules | 16.5.3 | MIT | clean |

`npm audit` reported no known vulnerabilities in the frontend lockfile on 22 Dec 2026.

## Tools outside the package manifests

| Tool | Rule | Used for |
|---|---|---|
| Git | ENV-01, current | source control |
| Python | ENV-02, 3.12.x | backend and `scripts/*.py` |
| Node.js | ENV-03, LTS 24.x | frontend, mock API, Playwright |
| PostgreSQL with `psql` | ENV-04, 18.x in CI and on Neon, 16 or newer locally | database, tests, scratch databases |
| PostgreSQL extensions `pgcrypto`, `pg_trgm` | CON-13 | HMAC in seeds and parity tests, similarity search |
| GitHub CLI `gh` | ENV-05, current | optional for separately authorized hosted work; not needed locally |
| Chromium through Playwright | ENV-08 | end-to-end tests, accessibility scans, screenshots |
