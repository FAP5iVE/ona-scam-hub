# 01 · Agent rules

## 0. Who does the work

The owner sets scope and resolves decisions. The coordinating agent assigns ready tasks to named builders, checks dependencies and path conflicts, and assigns independent reviewers. Builders can run at the same time on distinct tasks; each works one assignment at a time and does not create untracked assignments. Read the task card and cited specifications before editing. Communicate through the coordinator, not a remote service. See [work structure](04-WORK-STRUCTURE.md) for isolation and handoff.

## 1. Authority order

When two documents disagree, the higher one wins. If the conflict blocks the task, stop and file a change request (section 7). Do not pick a side silently.

1. `docs/spec/03-PRODUCT-RULES.md`: roles, identifiers, status model, independence rule, appeals, privacy guardrails.
2. `docs/spec/07-API-CONTRACT.md` and `contracts/openapi.v1.yaml` (kept identical in meaning; if they differ, the markdown wins and the YAML is a bug).
3. `docs/spec/04-DB-SPEC.md`, `06-BACKEND-SPEC.md`, `09-FRONTEND-SPEC.md`, `13-QUALITY-SECURITY-DEPLOY.md`.
4. `docs/plan/06-STACK-AND-CONSTRAINTS.md` and `07-DECISIONS-DELTA.md`.
5. `docs/plan/03-IMPLEMENTATION-PLAN.md` (task cards) and `04-WORK-STRUCTURE.md`.
6. `docs/plan/05-UI-DIRECTION.md` for everything the end user sees.
7. Anything an agent writes (notes, comments, the handoff). Lowest.

The original files `02`, `05`, `08`, `10`, `11`, `14`, `15` (learner routine, day blocks, two-person split) are retired. Read them only for the Docs links and the Verify ideas inside the day blocks.

## 2. Hard boundaries

Never do these. A change that does one is rejected whatever else it contains.

- Write real personal data anywhere: no real phone numbers, emails, names, handles. Use the declared synthetic block (`+265 999 000 xxx` style, see `shared/synthetic.md`) and `example.test` domains.
- Commit a secret, include one in an agent prompt or handoff, or log one.
- Build SQL with f-strings, `%` formatting or concatenation. Named parameters only.
- Return a field to the public that the contract does not list. Response models use `extra="forbid"`; Zod response schemas are strict.
- Show a count, tag or date for a status below HIGH_RISK, or write "scammer", "fraud" or "criminal" about an identifier.
- Add a dependency, framework, service or tool that is not in `06` and `docs/DEPENDENCIES.md`.
- Change a spec, the contract, a pinned string or a migration that is already merged. Raise a change request instead.
- Edit a file outside the paths your task card allows (`04` §3).
- Turn a failing test into a passing one by loosening the assertion, skipping it or deleting it, unless the spec changed and a change request is approved.
- Leave a dev backdoor: no hard-coded reporter, no auth bypass flag, no `if ENV == "dev"` that weakens a rule (the console OTP sender is the one allowed exception).


## 3. How a task runs

1. The coordinator checks the active wave, prerequisite task trailers on local main, allowed paths and current assignments. Claim each task once.
2. The builder reads the card and cited specs, works on a local task branch in an isolated worktree when there are concurrent writers, and derives rule tests from the specs.
3. Run the card checks and report the base, changed paths, tests and actual results. Do not commit incomplete work or edit another agent’s branch.
4. An independent reviewer checks the actual candidate diff and reruns relevant checks. User-facing changes also get a UI review. The author fixes findings; changed work is reviewed again.
5. When done, the coordinator integrates locally, checks the combined result and records completion with a local commit ending in the original task trailer: Task: <ID>. Do not push, open pull requests or modify hosted services as part of the local workflow. A partial task is not a completed trailer.

## 4. Definition of done (every task)

- The behaviour in the card exists and its "Done when" checks pass.
- Tests cover the happy path and at least one failure path per public function, repository method, service method and endpoint. Rule-heavy code gets table-driven tests.
- Errors are domain exceptions with stable codes. No bare `except`. No `print`. No swallowed errors.
- Logs are structured, carry the request id, and contain no identifier, token, OTP, password or free text (ids and masked values only).
- Loading, empty and error states exist for every screen the task touches (frontend).
- Update affected architecture, security, privacy, deployment or contract documentation with the task. Record substantive decisions in `docs/decisions.md` (template in `07`).
- Coverage targets of `13` §3 are not lowered by the change.

## 5. The check command

`scripts/check [--lane <code>]` runs, for the paths your lane touched: ruff, mypy, pytest (with the lane's database), frontend typecheck, eslint, prettier check, vitest, `scripts/guards.py`, and the contract coverage script. Run the full checks on the integrated local candidate as well; fix the cause of failures.

## 6. Dependencies

A new package needs an owner decision. Propose a change to the dependency allow-list with exact version, purpose, alternatives, licence and audit result. Do not install it as a project dependency until accepted.

## 7. Change requests

A spec, the contract, the plan or a pinned string must change only through a change request file `docs/change-requests/CR-NNN-title.md`:

```
Problem:        what in the spec cannot be built as written, with the section number
Evidence:       the failing test, the contradiction, or the platform fact
Options:        two or three, each with its consequence
Recommendation: one of them
Touches:        files and tasks affected
```

The agent marks its task `blocked`, continues with work that does not depend on the answer, and does not guess. The owner approves the decision before the coordinator integrates the CR and the matching spec edit locally. Contract changes edit `07` first, then `contracts/`, then code.

## 8. Escalation: when to stop and ask

Stop and ask the owner (in the handoff or a CR) when:
- a platform behaves differently from `16` (card required, limit lower, extension refused);
- a rule in `03` can be read two ways and the choice changes behaviour users see;
- a security or privacy trade-off has no answer in `13`;
- a task would take more than twice the size its card implies (scope has drifted);
- the only way to pass a check is to weaken it.

Do not ask about anything the spec answers. Search first.

## 9. Do not look machine-made

This section is a rule, not a taste note. The reviewer rejects work that shows these tells. They apply to code, tests, commits, docs, copy and interface alike.

### 9.1 Code

- Comments explain why, never what. Delete `# Create the connection pool`, `// Handle the click`, section banners, and docstrings that repeat the signature. A public function gets a docstring only when its behaviour is not obvious from name and types (rules, units, failure modes).
- No leftover scaffolding: no `TODO` without a task ID, no commented-out code, no placeholder text, no `foo`, `bar`, `example`, `data`, `result`, `item`, `temp`, `handler`, `manager` as names unless the domain says so (`Database` is named in the spec and is fine).
- Name things with the glossary in `04` §8. Do not invent synonyms. A report is a report, an identifier is an identifier, a flag is only the public word for a High Risk feed entry.
- One way to do each thing. If `fetch_one` exists, do not write a second helper that does the same. Search before adding.
- No defensive code for cases the types and constraints already rule out. No `try` around code that cannot raise the caught error. No `Optional` on a value that is never null.
- No generic utility files (`utils.py`, `helpers.ts`, `common.ts` is allowed only where the spec names `schemas/common.py`). Put code where its domain lives.
- Tests read like specifications: names state the rule (`test_third_independent_reporter_makes_high_risk`), data is small and synthetic, no loops generating hundreds of near-identical cases unless table-driven from the shared files.
- Keep file and function sizes honest. A function that does not fit on one screen is split by meaning. No file over about 300 lines without a reason.
- Formatters decide whitespace and import order (ruff, prettier). Never hand-format against them.

### 9.2 Commits and changes

- Conventional commit subject, imperative, specific: `feat(lookup): return UNKNOWN for delisted identifiers`. Not `update files`, not `implement feature`, not `fix issues`.
- The body says why and what was surprising. No bullet recap of the diff. No emoji. No "This change introduces".
- One concern per task. A change over about 600 changed lines (excluding generated and lock files) is split unless the card is a single migration or fixture set.

### 9.3 Documents

- Plain sentences. Concrete nouns. Numbers with units. No "comprehensive", "robust", "seamless", "leverage", "delve", "crucial", "ensure that" padding, no rule-of-three lists written for rhythm, no closing summary that repeats the body.
- No emoji, no decorative headings, no bold sprinkled for emphasis. Tables only for lookups and comparisons.
- Dates as `12 Dec 2026`. Times with timezone when it matters.

### 9.4 Interface and copy

Everything user-facing follows `05-UI-DIRECTION.md`. The short version: it looks like a public notice board for a real service in Malawi, not a startup landing page. The banned list and the checks are in that file and are enforced by `scripts/guards.py` where a script can enforce them and by the reviewer where it cannot.
