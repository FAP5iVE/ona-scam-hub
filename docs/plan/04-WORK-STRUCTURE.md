# 04 · Work structure

## 1. Lanes

A lane owns the paths listed below. The coordinator assigns one ready card per builder and checks file overlap even between different lanes.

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

The independent reviewer is a role, not a lane. Any agent that did not write the change can review it. During waves 6 and 7 the QA lane agents must be agents that wrote none of the code they review.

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
3. **Ask the owner lane.** Everything else: open a change that touches the other lane's path, say so at the top of the handoff, and have it reviewed against that lane's rules, or file a change request.

Shared fixtures in `contracts/` and `shared/` are changed only by ARC tasks or by a CR. Frontend and backend both consume them and neither may edit them to make its own test pass.

## 4. Concurrent local execution

### 4.1 Assignment and isolation

The coordinator keeps a board of task ID, agent, local branch/worktree, allowed paths, dependencies, state and reviewer. A task is ready only after its wave opens and its prerequisites are complete on local main. Never dispatch two agents for the same task. Give concurrent writers separate local worktrees based on the same approved main revision, with separate test databases, environments and ports. In a tool that shares a checkout, concurrent editing is limited to explicitly disjoint paths; only the coordinator uses Git to stage, switch or commit there. Never run destructive database tests against another agent’s database.

### 4.2 Local integration

Each builder returns a complete diff, tests and residual risks. Review the exact working diff (including new files) or completed branch. Do not stage unrelated user edits. Integrate one reviewed change at a time; if the base changes in a way that affects a candidate, the builder resolves the conflict and the reviewer checks the new diff. Run combined checks, then record the task on local main with its Task: trailer. Pending review or a failing gate is not completion. Do not fetch, push or open a remote review. Hosted deployment cards remain future owner-authorized work.

### 4.3 Contract-first development

ARC establishes the contract, fixtures and pinned public wording first. The backend checks generated OpenAPI and serialized responses against the fixtures. The frontend validates the same fixtures and builds against the mock. At G5 the same journeys must pass against the real stack. Neither side edits a fixture to make a failing test pass.

### 4.4 Team size

One builder follows the critical path. With four builder slots, use ARC/QA, DB/BM, backend BP/BC/BA and frontend FP/FC/FA as pools, not fixed assignments. Reserve capacity for independent review; do not start agents just to fill slots. With more slots, split ready tasks only when paths and dependencies permit. With fewer, run batches and rotate reviewers; a reviewer must never be the author. Wave 0 is mostly sequential. The owner may ask the coordinator to launch, monitor or stop the workers.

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

## 5. Task cards

Each card defines its ID, prerequisite IDs, allowed work and observable acceptance checks. The UI checklist in 05 §8 applies to user-facing changes.

## 6. Local review handoff

Record task ID, base revision, branch/worktree, spec sections, changed files, verification commands and results, remaining decisions, and reviewer name and verdict. UI tasks include 360 px and 1024 px screenshots, reference page and component list. A resumed worker uses this handoff rather than duplicating work.

## 7. Reviewer checklist (every change)

The reviewer works from the local diff and the spec, not from the author’s description. Findings are `blocking`, `should fix` or `note`. Any `blocking` blocks local integration.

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
- The commit message and handoff are specific and plain.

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
