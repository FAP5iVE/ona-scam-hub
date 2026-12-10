# 00 · Start here

Ona Scam Hub: "Ona kaye usanatumize", see the risk before you send. A web app for Malawi where people check a phone number, email, social account or website before sending mobile money, and report scam attempts. Honest sellers can earn a shareable verified-seller page. Synthetic data only until a Malawian lawyer has reviewed it.

This folder is the version of the project plan written for AI chats that build the project one task at a time, each in its own cloud account. It replaces the learner routine, the day blocks and the two-person split from the original pack. The product rules, database spec, backend spec, API contract, frontend spec and quality checklist from the original pack are unchanged and stay authoritative (copied into `docs/spec/` by task ARC-02).

## Words used in this pack

| Word | Meaning |
|---|---|
| chat, session | one conversation with an AI in one cloud account. Earlier drafts called these "agents"; the word is dropped because it suggests helpers inside one conversation, which is not how this project runs |
| builder chat | a chat that implements one task, or up to three tasks of one lane, and opens pull requests |
| reviewer chat | a different chat that reviews one pull request and turns on auto-merge |
| UI reviewer chat | a different chat that checks the interface of one pull request |
| dispatcher | the owner, or an optional read-only chat that tells the owner which chats to start next |
| lane, task, wave, gate | as defined in `04` §1, `03` and `02` |

Every chat works alone and on one task at a time. No chat starts subagents, helper agents or parallel work inside itself, and none uses git worktrees (`01` §0). Parallel work comes only from the owner running several chats at once.

## Who reads what

| You are | Read in this order |
|---|---|
| The owner | `OWNER-SETUP-GUIDE.md`, then `HOW-TO-RUN-THE-CHATS.md`, then `02-ROADMAP.md`, then `07-DECISIONS-DELTA.md` (inputs I-1 to I-5 are yours) |
| A builder chat | `08` master prompt (it lists exactly what to read), then `01`, your task card in `03`, the spec sections the card cites |
| A reviewer chat | `01` §2 and §9, `04` §7, `08` §3 or §4, the task card, the cited spec sections |
| A dispatcher chat (optional) | `08` §8, then `02`, `04` §4, and `scripts/status.py --ready` |

## The files

| File | Holds |
|---|---|
| `01-CHAT-RULES.md` | authority order, hard boundaries, how a task runs, definition of done, change requests, how not to look machine-made |
| `02-ROADMAP.md` | waves, the parallel map, critical path, gates G0 to G8, scope tiers and cut order, risks, calendar targets |
| `03-IMPLEMENTATION-PLAN.md` | 108 task cards across 9 waves, each with needs, build and done-when |
| `04-WORK-STRUCTURE.md` | lanes, repository layout, path ownership, separate cloud chats, contract-first parallelism, PR template, reviewer checklist, glossary |
| `05-UI-DIRECTION.md` | visual and copy direction, tokens with checked contrast, forbidden patterns, UI consistency protocol and checklist |
| `06-STACK-AND-CONSTRAINTS.md` | the register: constraints, tools, libraries, accounts, environment variables, each with an ID |
| `07-DECISIONS-DELTA.md` | new decisions, conflicts found in the original pack and how they are settled, missing inputs, owner inputs |
| `08-CHAT-PROMPTS.md` | paste-ready prompts for builders, reviewers, UI reviewers, bug fixes |
| `HOW-TO-RUN-THE-CHATS.md` | the owner's guide to starting and running the separate chats: which prompt goes to which chat, how many at once, where the documents live (kept by the owner, not copied into the repo) |
| `OWNER-SETUP-GUIDE.md` | the owner's separate guide: install, accounts, secrets, hosting, in the order the waves need them |

## Original files, status

| Original | Status |
|---|---|
| `03` product rules, `04` DB spec, `06` backend spec, `07` API contract, `09` frontend spec, `13` quality, security, deploy | in force, unchanged |
| `12` decisions | continued in `docs/decisions.md` with the rows from `07` here |
| `16` platforms | its facts live on in `06` §3; its schedule is replaced by the owner's setup order |
| `01` roadmap, `02` working agreement, `05`, `08`, `10`, `11` sprint docs, `14` progress, `15` team split, `MASTER_PROMPT`, `HANDOFF`, `PROGRESS`, `DECISION_LOG`, `TASKS.md`, `roadmap.json` | retired; read only for the Docs links and Verify ideas inside the day blocks |
| `TRACKER_BUILD_BRIEF.md`, `tools/generate_roadmap.py` | out of scope for this build; the tracker was for the learner routine and is not needed when status comes from git |

## The idea in five lines

1. One contract (`contracts/`) and one set of shared fixtures (`shared/`) sit between frontend and backend, so both can be built at the same time.
2. Ten lanes with owned paths let up to eight chats work without editing each other's files.
3. Nine gates, each a script, decide when the next wave opens. Nobody argues with a gate; they fix the cause.
4. Every PR is reviewed by a chat that did not write it. The hardening wave is done by chats that wrote none of the code.
5. Everything the end user sees follows one written direction, checked by a separate chat, so nothing looks templated.
