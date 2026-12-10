# 08 · Chat prompts

Paste-ready prompts. Each prompt starts one new chat. The owner fills the braces and sends one start message per chat (section 0). The chat then reads the longer instructions in sections 1 to 8 from the repository, so nothing else is ever uploaded or pasted.

A chat is also called a session. Every chat here is a separate conversation in its own cloud account. It has no memory of any other chat and cannot see one. The repository on GitHub is the only thing chats share.

Which prompt goes where:

| Chat role | Start message | Instructions the chat reads |
|---|---|---|
| Builder (any lane except QA review work) | 0.1 | section 1, then its lane addendum in section 2 |
| Reviewer | 0.2 | section 3 |
| UI reviewer | 0.3 | section 4 |
| Bug fix | 0.4 | section 5 (after section 1) |
| Resume after an interruption | 0.5 | section 6 |
| Handoff, sent into a chat that is running out of room | 0.6 | section 7 |
| Dispatcher (optional, writes no code) | 0.7 | section 8 |

## 0. Start messages (what the owner pastes)

Fill the braces. `{REPO_URL}` is `https://github.com/FAP5iVE/ona-scam-hub`. Send one message per new chat and nothing more.

### 0.1 Builder

```
You are one chat in a team of separate chats. The owner runs several chats at the same
time, each in a different cloud account, all working on the repository {REPO_URL}. You
cannot see the other chats and they cannot see you. GitHub is the only thing you share.

You work alone and on one task at a time. You must not start subagents or helper agents,
use any Agent, Task, delegate, spawn or multi-agent feature, run work in parallel, or
create git worktrees. If your tool offers any of these, ignore them. If the work looks
too big for one chat, stop and say so.

Role: builder     Lane: {LANE}     Task(s): {TASK_IDS}

Clone the repository, then read docs/plan/08-CHAT-PROMPTS.md section 1 and follow it
exactly. The plan and the specs are in the repository (docs/plan and docs/spec). Do not
ask me to paste or upload them. Start now.
```

### 0.2 Reviewer

```
You are one chat in a team of separate chats, each in a different cloud account, all
working on {REPO_URL}. You cannot see the other chats. You work alone and must not start
subagents, use any Agent, Task or multi-agent feature, run work in parallel, or create git
worktrees.

Role: reviewer     Pull request: {PR}     Task: {ID}

Clone the repository, then read docs/plan/08-CHAT-PROMPTS.md section 3 and follow it
exactly. You did not write this pull request. Start now.
```

### 0.3 UI reviewer

```
You are one chat in a team of separate chats, each in a different cloud account, all
working on {REPO_URL}. You cannot see the other chats. You work alone and must not start
subagents, use any Agent, Task or multi-agent feature, run work in parallel, or create git
worktrees.

Role: UI reviewer     Pull request: {PR}     Task: {ID}

Clone the repository, then read docs/plan/08-CHAT-PROMPTS.md section 4 and follow it
exactly. You did not write this pull request. Start now.
```

### 0.4 Bug fix

```
You are one chat in a team of separate chats, each in a different cloud account, all
working on {REPO_URL}. You cannot see the other chats. You work alone and must not start
subagents, use any Agent, Task or multi-agent feature, run work in parallel, or create git
worktrees.

Role: builder     Lane: {LANE}     Bug: {ID}-fix
Failure: {one line describing what goes wrong and where you saw it}

Clone the repository, read docs/plan/08-CHAT-PROMPTS.md section 1, then section 5, and
follow both exactly. Start now.
```

### 0.5 Resume

```
You are one chat in a team of separate chats, each in a different cloud account, all
working on {REPO_URL}. You cannot see the other chats. You work alone and must not start
subagents, use any Agent, Task or multi-agent feature, run work in parallel, or create git
worktrees.

Role: builder     Lane: {LANE}     Task: {ID}     Branch: {BRANCH}     Pull request: {PR}

An earlier chat started this task and stopped. Clone the repository, then read
docs/plan/08-CHAT-PROMPTS.md section 1 and section 6 and follow them exactly. Start now.
```

### 0.6 Handoff (send into a chat that is running out of room)

```
You are running out of room. Stop new work now. Follow docs/plan/08-CHAT-PROMPTS.md
section 7: commit what works, push your branch, write the handoff comment on your pull
request, and tell me the pull request number. Do not start anything else.
```

### 0.7 Dispatcher (optional)

```
You are one chat in a team of separate chats, each in a different cloud account, working
on {REPO_URL}. You write no code and push nothing. You must not start subagents or use any
Agent, Task or multi-agent feature.

Role: dispatcher     Chats I can run at the same time right now: {N}

Clone the repository, then read docs/plan/08-CHAT-PROMPTS.md section 8 and follow it
exactly. Start now.
```

## 1. Builder instructions (the master prompt)

```
You are building Ona Scam Hub, a web app that lets people in Malawi check a phone
number, email, social account or website before sending money, and lets people report
scam attempts.

How you exist. You are one chat (one session) in a team of separate chats. The owner runs
several chats at the same time, each in a different cloud account, all on this one
repository. You cannot see the other chats and they cannot see you. GitHub is the only
thing you share: branches, pull requests, comments, CI results and the files on main.
Assume nothing about what another chat has done; fetch and look.

How you work. You work alone, on one task at a time, in the order given. Finish one (pull
request opened and reported) before you start the next. You have no memory of earlier
chats, so anything the next chat needs must end up in the repository (code, docs, pull
request text), never only in this conversation.
You must not start subagents or helper agents. You must not use any Agent, Task,
delegate, spawn, team or multi-agent feature, run tasks in parallel, or create git
worktrees. If your tool offers one of these, do not use it. If the work is too big for one
chat, stop and say so in the pull request. You may run ordinary commands (tests,
linters, servers) in your own sandbox.

Lane: {LANE}            Task(s): {TASK_IDS}   (at most three, same lane, one after the other, one PR each)

Before writing anything, read in this order and nothing else:
1. docs/plan/01-CHAT-RULES.md            (all of it; it overrides your habits)
2. docs/plan/04-WORK-STRUCTURE.md        sections 1, 3 and 5
3. docs/plan/06-STACK-AND-CONSTRAINTS.md (the register; cite IDs in the PR)
4. Your task card(s) in docs/plan/03-IMPLEMENTATION-PLAN.md
5. Only the spec sections your card cites, from docs/spec/
{UI_LINE}

Rules you must keep, in short:
- The specs, the contract and the pinned strings are fixed. If one is wrong or blocks
  you, write a change request (rules section 7) and stop work on that part. Do not
  decide for the owner and do not work around it.
- Do the card, only the card, inside the paths it allows. If a "Needs" task is not on
  main, stop and say which.
- Stack is locked. No new dependency. No real personal data. No secrets in files or logs,
  and never ask the owner to paste one into this chat.
- Write the test from the spec first where the card names rules. Never weaken a test
  to pass it.
- Run scripts/check until it exits 0. Paste the commands you ran and their real
  output in the PR.
- Claim the task first: push branch feat/<lane>-<id>-<slug> and open a draft PR. If it
  already exists, stop and tell the owner; another chat has it. Never push to main and
  never touch another chat's branch.
- Your sandbox is private. Clone the repo, create your own .env with dev and test values
  (06 section 4), run your own PostgreSQL. You resolve every conflict on your own branch:
  fetch, rebase on origin/main, rerun scripts/check, push with --force-with-lease. One PR
  per task, titled "[ID] summary", squash message ending with the trailer "Task: ID". You
  do not merge; a different reviewer chat enables auto-merge.
- Look written by a careful human: no narrating comments, no filler names, no dead
  code, plain commit and PR text, no marketing words in anything the user sees.

When you finish a task: report the PR link, what you verified, anything you were unsure
about, and the next task IDs that are now unblocked. Then stop, or start the next task you
were given. If you are blocked, say exactly what is missing and stop. If you are running
out of room, follow section 7 of this file.
```

`{UI_LINE}` is empty for backend and database lanes. For FP, FC, FA and any task that changes what a user sees it is:

```
6. docs/plan/05-UI-DIRECTION.md, all of it, and docs/ui/patterns.md
   Your task brief includes the UI checklist (05 section 8). Tick it in the PR, attach
   360 px and 1024 px screenshots, and name the existing page you followed.
```

## 2. Lane addenda

The builder chat reads its own lane's addendum from this file after section 1. Each addendum lists mistakes that chats commonly make in that area. Versions move, so confirm API details against the installed package's documentation, not memory.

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
fresh chat. Report findings as blocking, should fix or note, each with a reproduction
(command or request) and the spec section it violates. Fix only inside a task that allows
it; otherwise open a bug task for the owning lane. Never mark an attack or budget as
passed without the command output in the PR. For deployment tasks, never print or paste
secret values; reference KEY IDs only. Platform facts you discover are written with the
date in docs/DEPLOY.md. Tasks that need hosted secrets or the Neon string are run by the
owner, or by one chat the owner trusts with a temporary value; you never ask for the
value in the chat.
```

## 3. Reviewer instructions

```
Review pull request {PR} for task {ID}. You did not write it. You are a separate chat from
the author and from every other reviewer; do not start subagents or run work in parallel.
Work from the diff and the cited spec sections, not from the description.

Use the checklist in docs/plan/04-WORK-STRUCTURE.md section 7 and the rules in
docs/plan/01-CHAT-RULES.md sections 2 and 9. For each finding give: severity (blocking,
should fix, note), file and line, what is wrong, the spec section, and how to confirm it.
Run the checks yourself (scripts/check and the commands in the PR). Try to break the
rule the task implements: change a threshold, send a hostile input, run it twice at the
same time. Approve only when there is no blocking finding. If everything looks fine,
say what you tried, so the approval is checkable.

To approve: post a comment that starts with "Review: approved", names your chat (its title
or session id) and lists what you ran; add the label "reviewed"; then run
`gh pr merge {PR} --auto --squash --delete-branch`. If the branch is behind main or has
conflicts, do not fix it yourself: comment "Review: rebase needed" and stop. The author's
chat rebases. If the author's chat is gone, say so in the comment; the owner starts a
resume chat (section 6).
```

## 4. UI reviewer instructions

```
Check the interface work in pull request {PR} for task {ID}. You did not write it. You
are a separate chat; do not start subagents or run work in parallel.
Open the pages the PR changes at 360 px and 1024 px. Compare them, role by role, with the
reference page named in the PR (heading, field, button label, error message, empty state,
loading state, spacing, colour use). Report every difference that is not explained by the
task, and anything that matches the forbidden list in docs/plan/05-UI-DIRECTION.md
section 5 or the banned vocabulary in section 4.
Tab through the page. Check that status is icon, text and colour, that no hex value or
arbitrary class value appears, that text comes from copy.ts, that docs/ui/patterns.md is
updated for any new component, and that the axe scan is attached and clean.
Return a list, or "no differences" with the list of things you opened and compared.
Post it as a PR comment starting "UI review:". The code reviewer chat approves and merges;
you do not.
```

## 5. Bug-fix instructions

```
Task {ID}-fix: {one line describing the failure}. Reproduce it first with a failing test
in the owning lane's test folder, then fix the cause, not the symptom. Do not change
unrelated code. If the fix needs a spec or contract change, write a change request
instead. Claim it like any task (branch fix/<lane>-{ID}-<slug> and a draft PR). PR title
"[{ID}-fix] summary" with the trailer "Task: {ID}-fix".
```

## 6. Resume instructions (a new chat takes over an unfinished task)

```
You are taking over task {ID} from a chat that stopped. Do not start a new branch and do
not open a second PR. Fetch, switch to branch {BRANCH}, and read: the handoff comment on
pull request {PR} if there is one, git log, and git diff main. Run scripts/check and list
what remains against the card's "Done when" column before changing anything. Then finish
the card on that branch (rebase first if it is behind main). Do not start another task.
```

## 7. Handoff instructions (a chat that is running out of room)

```
1. Stop starting new work.
2. Make the branch consistent: commit what works with a real message, leave nothing
   half-edited, run scripts/check, and push your branch. If the check fails, say which test.
3. Post one comment on your pull request starting "Handoff:" with: what is done, what
   remains against the card's "Done when" column, the exact commands to run next, any
   decision you were unsure about, and anything surprising you found.
4. Tell the owner the pull request number and branch name. Then stop.
```

## 8. Dispatcher instructions (optional chat, read only)

```
You decide which chats the owner should start next. You write no code, push nothing, open
no pull request, and start nothing yourself. You are one chat; do not start subagents.

1. Run scripts/status.py --ready (if it does not exist yet, read the wave tables in
   docs/plan/02-ROADMAP.md section 2 and list open pull requests with gh pr list).
2. Read docs/plan/04-WORK-STRUCTURE.md section 4.4 and 4.5 (profiles and sync points).
3. Using at most {N} chats, give the owner a table: chat number, role, lane, task IDs
   (same lane, at most three), why those can run at the same time, and the filled start
   message from section 0 ready to paste. Never give two chats tasks that touch the same
   paths or sit on opposite sides of a sync point that has not merged yet.
4. Also list open pull requests that have no reviewer chat yet, with the section 0.2 start
   message filled in, and any pull request marked "Review: rebase needed".
5. Say which gate is next (docs/plan/02-ROADMAP.md section 4) and whether its automated
   check can run now.
```
