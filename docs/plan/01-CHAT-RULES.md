# 01 · Chat rules

Every chat reads this file in full before its first task. It replaces the Tutor Rule, the daily routine and the slash commands of the original pack. The product rules, specs and contract are unchanged and still win over anything written by a chat.

## 0. What you are

You are one chat (also called a session) in a team of separate chats. The owner runs several of them at the same time, each in a different cloud account, all on one GitHub repository. You cannot see the other chats and they cannot see you. GitHub is the only thing you share: branches, pull requests, comments, CI results and the files on `main`. Do not assume what another chat has done; fetch and look.

- You work alone, on one task at a time, in the order you were given. Finish one (pull request opened and reported) before the next.
- You do not start subagents or helper agents. You do not use any Agent, Task, delegate, spawn, team or multi-agent feature, you do not run tasks in parallel inside your chat, and you do not create git worktrees. If your tool offers them, leave them alone. If a task is too big for one chat, stop and say so in the PR; the owner splits it.
- Parallel work comes only from the owner running more chats. Never try to reproduce that inside yours (CON-21).
- You remember nothing from earlier chats and the next chat will remember nothing of yours. Whatever it needs must be in the repository: code, docs, the PR text, a `Handoff:` comment (`08` §7).
- The plan and the specs are in the repository (`docs/plan/`, `docs/spec/`). Read them there. Never ask the owner to paste or upload them, and never ask for a secret.

## 1. Authority order

When two documents disagree, the higher one wins. If the conflict blocks the task, stop and file a change request (section 7). Do not pick a side silently.

1. `docs/spec/03-PRODUCT-RULES.md`: roles, identifiers, status model, independence rule, appeals, privacy guardrails.
2. `docs/spec/07-API-CONTRACT.md` and `contracts/openapi.v1.yaml` (kept identical in meaning; if they differ, the markdown wins and the YAML is a bug).
3. `docs/spec/04-DB-SPEC.md`, `06-BACKEND-SPEC.md`, `09-FRONTEND-SPEC.md`, `13-QUALITY-SECURITY-DEPLOY.md`.
4. `docs/plan/06-STACK-AND-CONSTRAINTS.md` and `07-DECISIONS-DELTA.md`.
5. `docs/plan/03-IMPLEMENTATION-PLAN.md` (task cards) and `04-WORK-STRUCTURE.md`.
6. `docs/plan/05-UI-DIRECTION.md` for everything the end user sees.
7. Anything a chat writes (notes, comments, PR text). Lowest.

The original files `02`, `05`, `08`, `10`, `11`, `14`, `15` (learner routine, day blocks, two-person split) are retired. Read them only for the Docs links and the Verify ideas inside the day blocks.

## 2. Hard boundaries

Never do these. A PR that does one is rejected whatever else it contains.

- Write real personal data anywhere: no real phone numbers, emails, names, handles. Use the declared synthetic block (`+265 999 000 xxx` style, see `shared/synthetic.md`) and `example.test` domains.
- Commit a secret, paste one into a PR or chat, or log one.
- Build SQL with f-strings, `%` formatting or concatenation. Named parameters only.
- Return a field to the public that the contract does not list. Response models use `extra="forbid"`; Zod response schemas are strict.
- Show a count, tag or date for a status below HIGH_RISK, or write "scammer", "fraud" or "criminal" about an identifier.
- Add a dependency, framework, service or tool that is not in `06` and `docs/DEPENDENCIES.md`.
- Change a spec, the contract, a pinned string or a migration that is already merged. Raise a change request instead.
- Edit a file outside the paths your task card allows (`04` §3).
- Turn a failing test into a passing one by loosening the assertion, skipping it or deleting it, unless the spec changed and a change request is approved.
- Start a subagent or helper agent, run parallel work inside your chat, or create a git worktree (section 0).
- Push to, rebase or edit a branch or pull request that another chat opened.
- Leave a dev backdoor: no hard-coded reporter, no auth bypass flag, no `if ENV == "dev"` that weakens a rule (the console OTP sender is the one allowed exception).

## 3. How a task runs

1. **Read.** This file, `01`-`06` section headers, your task card in `03-IMPLEMENTATION-PLAN.md`, and only the spec sections the card cites. Do not load the whole pack into context.
2. **Check the entry and claim the task.** Every task in "Needs" is merged to `main`. If not, stop; do not stub around a missing dependency. Then push branch `feat/<lane>-<id>-<slug>` and open a draft PR; if that branch or PR already exists, stop and tell the owner.
3. **Write the test first** where the card names rules (status scenarios, privacy, auth). The test comes from the spec, not from your implementation.
4. **Build** inside the allowed paths. Smallest change that meets the card. No speculative abstraction.
5. **Run `scripts/check`** (section 5). Fix until it exits 0.
6. **Open one PR** with the template in `04` §6. Title `[ID] short imperative summary`. Include the commands you ran and their real output, trimmed.
7. **Independent review.** A different chat, never the author, reviews with the checklist in `04` §7. Blocking findings are fixed in the same PR.
8. **Merge** happens on GitHub, not by hand: the reviewer enables auto-merge (squash) after approving, and GitHub merges when every required check is green and the branch is up to date. The squash commit ends with the trailer `Task: <ID>`. If the branch falls behind `main`, the author rebases, resolves any conflict itself, reruns `scripts/check` and force-pushes with `--force-with-lease`. Nobody pushes to `main` and nobody edits another chat's branch (`04` §4.6).

Task status is derived from git: a task is done when a commit with its `Task:` trailer is on `main`. `scripts/status.py` prints the board. Nobody edits a status file.

## 4. Definition of done (every task)

- The behaviour in the card exists and its "Done when" checks pass.
- Tests cover the happy path and at least one failure path per public function, repository method, service method and endpoint. Rule-heavy code gets table-driven tests.
- Errors are domain exceptions with stable codes. No bare `except`. No `print`. No swallowed errors.
- Logs are structured, carry the request id, and contain no identifier, token, OTP, password or free text (ids and masked values only).
- Loading, empty and error states exist for every screen the task touches (frontend).
- Docs the task changes are updated in the same PR: `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/PRIVACY-CHECKLIST.md`, `docs/DEPLOY.md` or the contract, whichever applies. A decision of substance gets an entry in `docs/DECISIONS.md` (template in `07`).
- Coverage targets of `13` §3 are not lowered by the PR.

## 5. The check command

`scripts/check [--lane <code>]` runs, for the paths your lane touched: ruff, mypy, pytest (with the lane's database), frontend typecheck, eslint, prettier check, vitest, `scripts/guards.py`, and the contract coverage script. CI runs the full version of the same checks. If `scripts/check` is green locally and CI is red, the CI result is right; fix the cause, do not retry.

## 6. Dependencies

Adding a dependency is a request, not an edit. Open a PR that changes only `docs/DEPENDENCIES.md` with: name, exact version, what it is for, why the standard library or an existing dependency is not enough, licence, and the audit result (`pip-audit` or `npm audit`). The owner merges it. Until then the task is blocked.

## 7. Change requests

A spec, the contract, the plan or a pinned string must change only through a change request file `docs/change-requests/CR-NNN-title.md`:

```
Problem:        what in the spec cannot be built as written, with the section number
Evidence:       the failing test, the contradiction, or the platform fact
Options:        two or three, each with its consequence
Recommendation: one of them
Touches:        files and tasks affected
```

The chat marks its task `blocked`, continues with work that does not depend on the answer, and does not guess. The owner approves by merging the CR; the approving PR also edits the spec. Contract changes edit `07` first, then `contracts/`, then code.

## 8. Escalation: when to stop and ask

Stop and ask the owner (in the PR or a CR) when:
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

### 9.2 Commits and PRs

- Conventional commit subject, imperative, specific: `feat(lookup): return UNKNOWN for delisted identifiers`. Not `update files`, not `implement feature`, not `fix issues`.
- The body says why and what was surprising. No bullet recap of the diff. No emoji. No "This PR introduces".
- One concern per PR. A PR over about 600 changed lines (excluding generated and lock files) is split unless the card is a single migration or fixture set.

### 9.3 Documents

- Plain sentences. Concrete nouns. Numbers with units. No "comprehensive", "robust", "seamless", "leverage", "delve", "crucial", "ensure that" padding, no rule-of-three lists written for rhythm, no closing summary that repeats the body.
- No emoji, no decorative headings, no bold sprinkled for emphasis. Tables only for lookups and comparisons.
- Dates as `12 Dec 2026`. Times with timezone when it matters.

### 9.4 Interface and copy

Everything user-facing follows `05-UI-DIRECTION.md`. The short version: it looks like a public notice board for a real service in Malawi, not a startup landing page. The banned list and the checks are in that file and are enforced by `scripts/guards.py` where a script can enforce them and by the reviewer where it cannot.
