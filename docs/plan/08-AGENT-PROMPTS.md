# 08 · Agent prompts

## 0. Start the team

Give this instruction to the coordinating agent:

> Coordinate the local Ona Scam Hub work. Read the roadmap, implementation cards, agent rules and work structure. Check the current local main, gate, task trailers and existing assignments. Launch builders for ready, non-overlapping tasks using the worker briefs below. Give each a lane, task, base, owned paths and acceptance checks. Reserve an independent reviewer. Monitor blockers, integrate verified work locally and report what finished. Ask the owner when a required input or decision is missing. No remote operations.

## 1. Builder brief

If the coordinator cannot launch workers, start one local agent per ready assignment in your agent client. Give each writer its own task worktree, for example `git worktree add -b feat/db-01-extensions ../ona-db-01 main` for DB-01 once G0 passes. Open each worktree in its own worker and send the brief below with its placeholders filled in. Start the independent assignments before waiting for results. Give a different agent the reviewer brief in section 3. The coordinator integrates locally; publish the finished commit only when the owner explicitly requests it.

> You own {TASK} in lane {LANE}, based on {BASE}, working in {WORKTREE}. Change only {PATHS}. Read 01-AGENT-RULES, 04-WORK-STRUCTURE §§1, 3, 5, the stack register, your task card and its cited specs. For UI work also read 05-UI-DIRECTION and the component registry. Verify prerequisites, implement the card, run its checks and return the local diff location, test results, open questions and blockers. Do not claim another task or commit partial work.

## 2. Lane addenda

The builder agent reads its own lane's addendum from this file after section 1. Each addendum lists mistakes that agents commonly make in that area. Versions move, so confirm API details against the installed package's documentation, not memory.

### ARC
```
You own the integration surface: layout, CI, scripts, contracts, shared fixtures, docs.
Scripts must run on Windows PowerShell and Linux CI (use Python, no bash-only syntax).
The contract files are the only coupling between frontend and backend; make them
complete and exact. Every operation carries x-roles and x-rate-limit-group. Fixtures
are real examples, not placeholders, and use only synthetic data.
```

### DB
```
Raw SQL only. Every statement runs under ON_ERROR_STOP. Each migration ends by recording
itself in schema_migrations. Enumerations are CHECK constraints on text, not enum types.
Every foreign key states ON DELETE. Constraint and index names are explicit
(pk_, fk_, uq_, ck_, ix_ + table + meaning). Primary keys are bigint identity. Timestamps
are timestamptz. Reference thresholds from app_settings; hard-code nothing.
hmac() comes from pgcrypto and returns bytea; pass the key as a psql variable, never in
a file. The audit trigger must tolerate current_setting('app.actor_id', true) being
null or empty. Every test file prints one PASS or FAIL line per assertion. Write the
failing-statement test for each constraint before relying on it. Never edit a migration
that is on main; ask through a change request.
```

### BP, BC, BA, BM (backend)
```
Layer rule: router -> schema -> service -> repository -> psycopg -> PostgreSQL. Routers
never import repositories. Repositories never import services or FastAPI. Services never
see HTTP types.
psycopg v3 only. Named parameters %(name)s. A literal percent sign inside a query that
receives parameters must be written %%. Build the pool with open=False and open it
explicitly; the connection check and timeouts matter because Neon sleeps. SET LOCAL
cannot take bind parameters; use select set_config(name, value, true).
Pydantic v2: response models use ConfigDict(extra="forbid"); never return a database row
object directly. Domain errors carry a stable code that matches contracts/errors.md.
Compare secrets and hashes with hmac.compare_digest. Never log identifiers, tokens, OTPs,
passwords or free text. No bare except, no print.
Anything that checks then inserts, claims, counts or consumes needs a constraint, a row
lock or ON CONFLICT, plus a test that runs it concurrently.
Thresholds come from app_settings through the cached helper. Public wording comes from
shared/public-copy.json through status_copy.py and nowhere else.
Every endpoint you add or change must match contracts/openapi.v1.yaml; the drift test
decides.
```

### FP, FC, FA (frontend)
```
Read the documentation for the installed Next.js, React, Tailwind, Zod and TanStack Query
versions (docs/VERSIONS.md). Recent majors made request APIs such as cookies(), headers()
and route params asynchronous, renamed middleware to proxy in Next.js 16, moved Tailwind
to CSS-first theme configuration, changed Zod string format helpers, and changed the
TanStack Query call signatures; do not rely on memory.
The browser never calls FastAPI and never sees a token. Server Components use
lib/api/server.ts; Client Components use lib/api/client.ts through /api/proxy. Secrets are
never NEXT_PUBLIC_.
Types come from z.infer; never write a type and a schema for the same shape. Response
schemas are strict. Forms are controlled components with safeParse; no form library.
Every query and mutation has loading, empty and error UI. POST /lookup is a mutation.
No identifier appears in a URL or a query key. All text comes from lib/copy.ts. Styling
uses tokens only (no hex, no arbitrary values). Use semantic HTML before ARIA.
Build against tools/mock-api first; a page is not done until QA-03 passes it against the
real backend.
```

### QA (hardening and deployment)
```
You must not have written any code you review. If you did, stop and ask the owner for a
fresh agent. Report findings as blocking, should fix or note, each with a reproduction
(command or request) and the spec section it violates. Fix only inside a task that allows
it; otherwise open a bug task for the owning lane. Never mark an attack or budget as
passed without the command output in the handoff. For deployment tasks, never print or paste
secret values; reference KEY IDs only. Platform facts you discover are written with the
date in docs/DEPLOY.md. Leave hosted work to a separately authorized deployment task.
Do not request hosted secrets in an agent prompt.
```

## 3. Independent reviewer

> Review {TASK} at {WORKTREE} against {BASE}. You did not author the change. Inspect all changed and new files, use 04 §7, run the relevant checks and exercise a failure path. Return findings with severity, file and line, evidence and expected behavior. State what you verified and whether the exact candidate is approved. No edits or commits in the author’s checkout.

## 4. UI reviewer

> Independently inspect {TASK} against its reference page at 360 and 1024 px. Check 05 §8 including keyboard navigation, state wording, accessibility and privacy. Return findings and evidence to the coordinator before integration.

## 5. Bug fix

> For {TASK}-fix, demonstrate {FAILURE} with a failing test, fix it within the owning lane, rerun checks and return the local handoff. A necessary contract change is a change request, not a silent fix.

## 6. Resume

> Resume {TASK} from {WORKTREE}, base {BASE}. Read the last handoff and inspect the existing diff and tests. Confirm the previous agent is no longer editing it. Complete only the remaining card checks.

## 7. Handoff

> Stop editing and report task ID, base, branch/worktree, changed paths, actual checks and results, what remains and questions for the owner. Leave incomplete work unstaged or identified as pending; do not mark it complete.

## 8. Coordinator dispatch routine

Check ready tasks against local task trailers, gate status and the active assignment list. Dispatch the next independent tasks together. Wait for their results, reassign unblocked work, schedule independent review and run combined checks before recording completion. If no agent-launch facility is available, the owner can start separate local workers with these briefs; their outputs come back to the same coordinator.
