# 04 · Work structure

How the work is divided so several chats can run at once without breaking each other, the plan, or the code quality.

## 1. Lanes

A lane is a set of paths plus the tasks that change them. A chat works inside one lane at a time. A chat is started for one task, or a small batch of tasks in the same lane, and ends when they are done. Two open chats never work in the same lane unless their tasks touch different paths.

| Code | Lane | Owns | Original slice |
|---|---|---|---|
| ARC | Architect and integrator | repo layout, CI, `scripts/`, `contracts/`, `shared/`, `docs/` except lane docs, dependency allow-list, change requests | foundations |
| DB | Database | `db/**` | S1+S3+S2+S4 tables |
| BP | Backend platform | `backend/app/{config,logging_config,exceptions,main}.py`, `app/db/`, `app/middleware/`, `app/api/deps.py`, `app/repositories/base.py`, tags/brands/audit repos, `tests/conftest.py` | foundations |
| BC | Backend: check, report, moderate | domain (enums, normalisation, keys, status), identifiers/reports/moderation/appeals repos, lookup/report/status/moderation/appeal services, their routers and schemas | S1 + S3 |
| BA | Backend: accounts and trust | `app/security/`, users/otp/tokens repos, auth/token/otp/rate-limit services, auth and admin routers, role dependencies | S2 |
| BM | Backend: merchants and reviews | merchants/reviews/analytics repos, services, routers, schemas, badge rules | S4 |
| FP | Frontend platform | `frontend/` config, `src/lib/**`, `src/components/{ui,layout,status}`, `src/app/api/**`, middleware/proxy, design tokens, mock API | foundations |
| FC | Frontend: check, report, moderate | pages and components for lookup, report, feed, account, appeal, moderation | S1 + S3 |
| FA | Frontend: accounts, merchants, admin | pages and components for auth, merchant, reviews, admin, audit | S2 + S4 |
| QA | Quality, security, operations | tests that span stacks (`e2e/`, load script, smoke script), reviews, deployment docs, release | hardening |

Task IDs start with the lane code: `BC-07`, `FA-03`.

The independent reviewer is a role, not a lane. Any chat that did not write the PR can review it. During waves 6 and 7 the QA lane chats must be chats that wrote none of the code they review.

## 2. Repository layout

```
.github/workflows/ci.yml
backend/            app/ tests/ requirements*.txt pytest.ini pyproject.toml
db/                 migrations/ seed/ queries/ tests/ scripts/ README.md
frontend/           src/ tests/ e2e/ package.json next.config.ts ...
contracts/          openapi.v1.yaml  errors.md  fixtures/<operation>/<case>.json
shared/             normalization-cases.json  public-copy.json  synthetic.md
tools/mock-api/     zero-dependency Node server that serves contracts/fixtures
scripts/            dbtool.py doctor.py check guards.py gate.py status.py contract_coverage.py ...
docs/
  spec/             03 04 06 07 09 13 (original files, byte-identical, hashes in SPEC-HASHES.txt)
  plan/             00-08 of this pack
  ui/               patterns.md  (living component and pattern registry)
  decisions.md  DEPENDENCIES.md  VERSIONS.md  ARCHITECTURE.md  SECURITY.md
  PRIVACY-CHECKLIST.md  DEPLOY.md  RUNBOOK.md  CONTRIBUTING.md  perf/  erd/  change-requests/
.env.example  .gitignore  .gitattributes  .editorconfig  .python-version  .nvmrc  README.md
```

Inside `backend/app/` and `frontend/src/` the file maps are exactly those in `06` §2 and `09` §3. Do not rename or relocate them.

## 3. Path ownership

A task card lists the paths it may change. The default rule is: a lane edits only its own paths. Cross-lane needs are handled in one of three ways, in this order.

1. **Interface first.** The owning lane publishes a small interface (a Protocol, a dependency function, a registry) in an earlier task. The consuming lane uses it. Examples: `get_current_user` (BA) used by BC routers; the moderation queue registry (BC) that BM adds merchant verification and review comments to.
2. **One-line registration.** Files that every lane must touch (router list in `app/api/routers/__init__.py`, the test factories file, the frontend nav links) are append-only lists. Any lane may add one line; the conflict on rebase is trivial and the author resolves it.
3. **Ask the owner lane.** Everything else: open a PR that touches the other lane's path, say so at the top of the PR text, and have it reviewed against that lane's rules, or file a change request.

Shared fixtures in `contracts/` and `shared/` are changed only by ARC tasks or by a CR. Frontend and backend both consume them and neither may edit them to make its own test pass.

## 4. Running chats in parallel

### 4.1 What each chat has

Each chat has one sandbox of its own: a fresh clone of the repository, its own `.env`, and its own PostgreSQL with the databases `ona_dev` and `ona_test`. Nothing is shared with another chat except GitHub, so tests never collide. No chat uses git worktrees or shares a working copy. Inside a chat the work is serial: one task at a time, no subagents, no helper agents, no parallel threads (`01` §0).


### 4.2 Branches and merging

- `main` is always green and is the only integration branch. Protected: pull request required, required status checks, no direct pushes (setup guide S-10). Chats push under the owner's GitHub account, and GitHub does not let an account approve its own pull request, so GitHub's "required approvals" setting stays off. The independent review is recorded as a PR comment that starts with `Review: approved` and lists what the reviewer tried; the `review-gate` check verifies that the comment and the label `reviewed` exist (section 4.6).
- Branch `feat/<lane>-<id>-<slug>` (or `fix/`, `docs/`). Rebase on `main` before opening the PR and before merging. Squash merge.
- A lane keeps at most two open PRs at a time. Small PRs merge fast and keep everyone's base fresh.
- Migrations: numbers are reserved by task (`03` waves 1-2 name them). A migration already on `main` is never edited; a fix is a new migration after first deployment and, before it, a CR plus a dev rebuild. Until the first deployment (wave 7) the owner may approve in-place edits via CR because dev databases are rebuilt.

### 4.3 Contract-first parallelism

The frontend and backend do not wait for each other.

1. ARC publishes `contracts/openapi.v1.yaml` and fixtures in wave 0.
2. Backend tests assert that every response model serialises each success fixture and that the generated OpenAPI matches the contract (drift test).
3. Frontend Zod schemas parse every fixture; the mock API serves them; pages are built and tested against the mock.
4. Integration (wave 5) points the frontend at the real API and runs the same E2E suite. A screen counts as done only after it passes against the real backend.

If a fixture is wrong, the fix is a CR on the contract, which both sides then pick up. Neither side edits it alone.

### 4.4 Concurrency profiles

Pick one. The plan works with any of them; only calendar time changes. A profile is the number of builder chats open at the same time. Each chat is short: it takes one task, or up to three tasks of one lane, then ends. The assignment says which lanes the open chats draw tasks from. Reviewer chats are extra and short; they do not count toward the number.

| Profile | Builder chats at once | Assignment |
|---|---|---|
| Solo | 1 | Follow the critical path in `02-ROADMAP.md` §3, then fill with non-critical tasks. Roughly: ARC, DB (to 004), BP, BC, DB (rest), BA, FP, BC (API), FC, BA, BM, FA, QA. |
| Pair | 2 | Chat A draws from ARC, DB, BP, BC, BM. Chat B draws from FP, FC, FA, then BA once the frontend is waiting on integration. QA lane is split by author rule. |
| Squad | 4 | A: ARC then QA. B: DB then BM. C: BP, BC, BA. D: FP, FC, FA. |
| Full | 6-8 | One chat per lane group: ARC, DB, BP+BC, BA, BM, FP, FC, FA. QA lane chats are fresh. |

More chats than lanes with open tasks is waste. `scripts/status.py --ready` lists tasks whose "Needs" are all merged and that no chat has claimed, grouped by lane, so the owner starts chats only for what is unblocked. `HOW-TO-RUN-THE-CHATS.md` gives the start order wave by wave.


### 4.5 Sync points

Work in different lanes can overlap freely except at these points, where one lane must finish before another can merge.

| Sync | Producer | Consumer | Why |
|---|---|---|---|
| S-A | ARC-07 contract, ARC-08 shared fixtures | BC, BA, BM, FP, FC, FA | everything codes against them |
| S-B | DB-01..04 (extensions, settings, users, identifiers) | BP-02, BC-02, BA-01 | test database and first repositories |
| S-C | DB-13 status functions, DB-15 views | BC-03 onward | repositories call them |
| S-D | BP-04 app factory and deps | every backend router | routers register there |
| S-E | BA-03 auth dependencies | BC-07, BM-01, moderation routers | role and user checks |
| S-F | BC-11 moderation queue registry | BM-02, BM-03 | merchant verification and review comments join the queue |
| S-G | Contract freeze v1.0 (G4) | FC, FA final work, QA | no endpoint changes after this |
| S-H | Wave 5 integration | QA, OPS | hardening starts on integrated code |

### 4.6 Separate cloud chats (how the owner runs them)

The owner runs each lane as a separate chat, each in its own cloud account and sandbox. The sessions cannot see each other. Their only shared state is GitHub, so GitHub carries every rule below.

Inside a chat. The work is serial: one task at a time, no subagents or helper agents, no parallel threads, no worktrees. The only parallelism in this project is the owner running more chats. A chat remembers nothing from earlier chats, so the repository is the memory.

Chat length. A builder chat takes one task, or up to three of the same lane one after another. A reviewer chat takes one pull request. A chat that is running out of room stops cleanly (`08` §7) and a new chat resumes the branch (`08` §6).

Who does what

| Job | Who | Never |
|---|---|---|
| Write code on a branch, push it, open the PR | the lane's chat (the author) | push to `main`; touch another chat's branch |
| Resolve conflicts | the author, on its own branch: `git fetch`, `git rebase origin/main`, fix, rerun `scripts/check`, force-push with `--force-with-lease` | someone else resolving it for them; resolving by deleting the other side's lines |
| Review | a different chat (reviewer prompt `08` §3 or §4) | the author reviewing its own PR |
| Merge | GitHub, automatically: the reviewer, after writing `Review: approved`, runs `gh pr merge <n> --auto --squash --delete-branch`, and GitHub merges when every required check is green and the branch is up to date | a chat merging by hand with failing or missing checks |
| Keep `main` green | the owner, with the ARC chat on call: a red `main` stops all merging until a fix PR lands | working on feature PRs while `main` is red |

Why the author resolves conflicts: only the author knows what its change meant, and a merge conflict is a question about meaning. Why GitHub merges and not a chat: merging is mechanical once checks pass, a single "merger" chat would become a bottleneck and could not tell a clean merge from a semantically broken one, and an automatic merge cannot be skipped or forgotten. A conflict never reaches `main`, because the branch must be up to date to merge (setup guide S-10); a PR that falls behind is sent back to its author with the message "rebase on main", by the reviewer or by the failing status.

Claiming a task. Chats cannot see each other, so a task is claimed on GitHub: as its first action a chat pushes branch `feat/<lane>-<id>-<slug>` and opens a draft PR titled `[ID] ...`. If a branch or PR for that ID already exists, it stops and tells the owner. `scripts/status.py --ready` leaves out tasks with an open PR or branch.

Each sandbox is a private machine, so no chat needs a worktree or a special database name. Each chat clones the repo, creates its own `.env` with dev and test values, and runs its own PostgreSQL. Hosted secrets, Neon strings and the owner's `.env.remote` are never given to a cloud session; tasks that need them (QA-01 database step, QA-16, QA-17) are run by the owner or by one session the owner trusts with a temporary value.

Two review rules that keep this honest across accounts: the reviewer comment must name the reviewer session (its chat title or session id) and what it ran; and CI has a required check `review-gate` that fails unless the PR carries the comment and the label `reviewed`.

If each cloud account is connected to a different GitHub user who is a collaborator on the repository, GitHub's own required approval can be switched on instead of the comment rule (setup guide S-10). If they all use the owner's GitHub user, it cannot.

## 5. Task card format

Every task in `03` is one row. The columns mean:

- **ID**: lane code and number.
- **Needs**: task IDs that must be on `main` first. Empty means ready after its wave opens.
- **Build**: what to create or change, with paths. Spec sections to read are in brackets.
- **Done when**: observable checks. If a command is named, run it and paste the result in the PR.

A frontend task also carries the **UI checklist** (`05` §8). The reviewer for a UI task is a chat that did not write the page and checks it against that list, plus the screenshots the PR must attach.

## 6. Pull request template (`.github/pull_request_template.md`)

```
Task:            <ID>
Spec sections:   <list>
What changed:    two or three sentences, plain
How it was checked
  - <command>  ->  <result>
Rules touched:   <03 section numbers, or none>
Docs updated:    <files, or none>
Screenshots:     <360 px and 1024 px, UI tasks only>
Open questions:  <or none>
```

## 7. Reviewer checklist (every PR)

The reviewer works from the diff and the spec, not from the author's description. Findings are `blocking`, `should fix` or `note`. Any `blocking` stops the merge.

Correctness
- Behaviour matches the cited spec sections. Walk one failure path by hand.
- Tests would fail if the rule were broken (change a threshold in your head or in a scratch copy).
- Concurrency: anything with check-then-insert, claim or counter is protected by a constraint, a lock or `ON CONFLICT`, and tested.

Privacy and security
- No field outside the contract in any public response. No raw identifier, free text, token, OTP or password in logs, errors or URLs.
- Every new endpoint has a role in the contract and a test that proves 401 and 403.
- Inputs validated at the edge and by a constraint in the database.

Structure
- Layer rule holds: router, schema, service, repository, database. No router imports a repository.
- No duplicated rule. Thresholds come from `app_settings`; wording comes from `shared/public-copy.json`.
- Paths changed are inside the card's allowed paths.

Cleanliness (section 9 of `01`)
- No narrating comments, dead code, generic names, unused exports, leftover debug output.
- Commit and PR text is specific and plain.

UI tasks add `05` §8.

## 8. Glossary (use these words, nowhere else invent new ones)

| Term | Meaning |
|---|---|
| identifier | a phone number, email, social account or website host that can be reported or looked up |
| lookup | a visitor checking one identifier (`POST /lookup`) |
| lookup key | HMAC-SHA256 of `TYPE:normalised value`, stored as bytes, used to find an identifier without exposing it |
| report | one user's structured claim that an identifier was used in a scam attempt |
| counting report | a report in status `open` or `accepted` |
| independent reporter | a reporter who meets every condition in `03` §5 |
| anomaly hold | the flag that keeps an identifier at PENDING_REVIEW after a suspicious burst |
| status | UNKNOWN (no row), PENDING_REVIEW, HIGH_RISK, UNDER_APPEAL, DELISTED |
| claim (moderation) | a moderator taking a queue item so no one else gets it; expires |
| claim (identifier) | a proven link between a user and an identifier (`identifier_claims`) |
| appeal | the owner of an identifier asking for it to be unlisted |
| merchant, badge level | a seller profile; unverified, phone_verified, business_verified, trusted |
| masked value | the public-safe form of an identifier (`03` §7, P6) |
| feed | the masked list of HIGH_RISK identifiers; the UI calls its entries "recent flags" |
| demo environment | the deployed synthetic-data system (`ENV=demo`) |
