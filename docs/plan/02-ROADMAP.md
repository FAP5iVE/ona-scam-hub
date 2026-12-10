# 02 · Roadmap

The original roadmap was a calendar built around one learner's hours. This one is built around dependencies. Work is grouped into waves; a wave opens when the previous gate passes, and inside a wave every lane that has ready tasks runs at the same time. Milestone names M0 to M11 from the original plan are kept so earlier references still make sense.

## 1. Waves

| Wave | Name | Lanes active | Original milestone | Gate |
|---|---|---|---|---|
| 0 | Ground | ARC | M0 | G0 |
| 1 | Foundations | DB, BP, BC, FP | start of M1, M3, M7 | G1 |
| 2 | Schema, data layer, auth core, frontend core | DB, BP, BC, BA, FP, FC, FA, ARC | M1+M2 (schema and SQL), M3 (data layer), M7 (UI shell) | G2 |
| 3 | Public API, rate limits, report flow, first deploys | BC, BA, FC, FA, FP, QA | M4 (public API), M5 (auth and security) | G3 |
| 4 | Moderation, appeals, merchants, reviews, admin, screens | BC, BM, BA, FC, FA, ARC | M6 (backend MVP), part of M9 | G4 |
| 5 | Integration | QA plus owners of failing lanes | M8, M9 | G5 |
| 6 | Hardening | QA (fresh chats), fixes from lanes | part of M10 | G6 |
| 7 | Deploy and release | QA, ARC | M10 | G7 |
| 8 | Handover and final release | ARC, QA | M11 | G8 |

## 2. Parallel map

Cells list task IDs that can run at the same time within that wave. A dash means the lane is idle and can be given to another chat. Chains inside a cell are written with arrows.

| Lane | W0 | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 |
|---|---|---|---|---|---|---|---|---|---|
| ARC | 01 → 02 → (03, 04, 05) → 06 → 07 → 08 → 09, 10 | – | 11 | – | 12 | – | – | – | 13 → 14, 15, 16, 17 |
| DB | – | 01 → (02, 03) → 04; 05 | (06, 07, 08, 09) → 10 → 11 → 12; 13 → 14 → (15, 16, 17); 18 → 19 | – | – | – | – | – | – |
| BP | – | 01 → 02 → 03 | 04 → (05, 06) | – | – | – | – | – | – |
| BC | – | 01 | 02 → 03 → 04 | 05 → 06 → 07 → 08 → 09 | 10 → 11 → 12 | – | – | – | – |
| BA | – | – | 01 → (02, 03) | 04 → 05 | 06 | – | – | – | – |
| BM | – | – | – | – | 01 → (02, 03) → 04; 05 optional | – | – | – | – |
| FP | – | 01 → 02 → (03, 04) → 05; 06 → 07 | 08 | 09 | – | – | – | – | – |
| FC | – | – | 01 | 02, 03 → 04 | 05, 06 | – | – | – | – |
| FA | – | – | 01 | 02 | 03 → 04 → 05; 06 | – | – | – | – |
| QA | – | – | – | 01 → 02 | – | 03 → (04, 05) | 06 to 12 in parallel → 13, 14 | 15 → 16 → 17 → (18, 19, 20, 21) → 22 | – |

Reading it: in wave 2 the database lane builds migrations 005 to 014 while the backend lanes build the data layer and auth against the tables already merged, and the frontend lanes build the lookup page and the login flow against the mock. Nothing in wave 2 waits for the frontend, and the frontend never waits for the backend.

## 3. Critical path

The longest chain of dependent tasks decides the finish. Shortening anything else does not help; putting more chats on these does.

```
ARC-01..09  ->  DB-01..04  ->  BP-02..04  ->  BA-01 -> BA-03
                    |
                    +->  DB-06 -> DB-13 -> DB-14 -> BC-02 -> BC-03 -> BC-04 -> BC-05
                                                                         |
                    BA-03 ----------------------------------------------> BC-06 -> BC-07 -> BC-10 -> BC-11 -> BC-12
                                                                                                               |
                                                                           ARC-12 (contract freeze) <-----------+
                                                                              |
                                                                           QA-03 -> QA-05 -> QA-06..14 -> QA-15..22 -> ARC-13..17
```

What is off the critical path and can slip without moving the end: DB-15 to DB-19 (the scale evidence), BM lane (merchants and reviews), all frontend work until integration, BA-04 to BA-06 in part, ARC-16 (stretch).

## 4. Gates

A gate is a command and a short owner check. `scripts/gate.py <n>` runs the automated part and prints each check with PASS or FAIL. A wave does not open until its gate passes. A failing check is fixed in the lane that owns it; gates are not waived by editing the checks (that needs a change request).

### G0 · Ground (M0)
Automated
- `scripts/doctor.py` exits 0.
- CI green on `main`; each job turns red when broken on purpose (recorded once).
- `scripts/guards.py` passes and every rule has a failing fixture.
- `scripts/contract_coverage.py` passes; spec hashes match.
- `shared/` files validate; no real-looking identifiers.
Owner checks
- Phone rules (I-1) confirmed; review decision D7 default accepted or changed (I-2); licence chosen or deferred (I-3).

### G1 · Foundations
Automated
- `dbtool rebuild` twice from empty through migration 004; `dbtool test` all PASS.
- `scripts/check --lane BP,BC` green; normalisation parity: Python loops over `shared/normalization-cases.json` with zero failures.
- Frontend: typecheck, lint, format, Vitest, build all green; schemas parse every fixture; proxy tests pass against the mock; Zod normaliser passes the same shared file.
- Contract coverage and guards green.

### G2 · Schema, data layer, auth core, UI shell (M1+M2, M3, M7)
Automated
- `dbtool rebuild` from empty applies migrations 001 to 014, seeds, and `dbtool test` shows every status scenario, constraint case, audit check and query count as PASS.
- Race claim test run 20 times with no duplicate.
- EXPLAIN evidence file exists with before and after timings; lookup at 1M rows index-backed.
- Backend: all repositories have 2+ tests per method; coverage meets `13` §3 for repositories; role matrix green for implemented routes; drift test reports no unexpected failures; leak test green.
- Auth: replay of a rotated refresh token kills the family; OTP lock tested; uniform failures proven.
- Frontend: lookup page and login flow pass against the mock; `docs/ui/patterns.md` lists every component; UI reviewer calibration recorded (ARC-11).
Owner checks
- Skim `db/seed/README.md` (scenario table) and the ERD. Confirm the review model (D7) matches what was built.

### G3 · Public API and auth hardening (M4, M5)
Automated
- Integration suite of 12 scenarios green; OpenAPI drift test has no failure for lookup, report, feed, retract, tags, brands, auth.
- Rate limits active on every route group in the contract; 429 tests green.
- `docs/SECURITY.md` has an entry for every OWASP row.
- Frontend: report flow, feed, account, session and refresh tests green against the mock; CSP and headers test green.
- Skeleton deploys: `/api/v1/health` reachable on Render and through Vercel.
Owner checks
- Open both live health URLs. Read the findings section in `docs/DEPLOY.md` (card required? regions? wake times?) and answer anything the chats flagged.

### G4 · Backend MVP and screens (M6)
Automated
- All backend tests green; coverage services 85, repositories 80, overall 75.
- Moderation concurrency test passes 20 runs; appeal timeline test shows correct public wording at every step.
- Contract tagged `contract-v1.0`; drift test has no expected failures.
- Frontend: every route in `09` §5 exists with loading, empty and error states; component tests green; UI checklist PR evidence present for every UI task; zero banned vocabulary.
Owner checks
- Approve the contract freeze and the scope. Decide whether to open the COULD items (evidence upload, stretch).

### G5 · Integration (M8, M9)
Automated
- The seven Playwright journeys pass against the real stack twice in a row and against the mock.
- Round-trip check has no unexplained difference.
- No identifier in any URL, storage or feed response (E2E scans).
Owner checks
- Run the app locally with the seeded data and click through lookup, report, appeal and the moderator view once.

### G6 · Hardened (part of M10)
Automated
- Attack script: every attack fails for the expected reason.
- `pip-audit` and `npm audit` clean or accepted in writing; secret scan clean over full history.
- Budgets of `13` §3 met or explained: lookup p95 under 100 ms at 1M identifiers, feed p95 under 150 ms, report submit p95 under 300 ms, first load transfer 250 KB or less, lookup page JavaScript 100 KB gzipped or less, LCP under 2.5 s on throttled mobile.
- Zero serious or critical axe violations on every top-level page.
- Three consecutive green full runs on `main`.
- `docs/PRIVACY-CHECKLIST.md` covers every column in the database.

### G7 · Live (M10)
Automated
- `scripts/smoke.py` green against the live URLs.
- Backup restored into a scratch database with matching counts; rollback drill done.
- Live API ignores a spoofed forwarded address; cookies are `Secure` and HttpOnly; demo notice visible.
Owner checks
- Use the live site from a phone on mobile data. Note the cold start time.

### G8 · Complete (M11)
Automated
- Clean-clone run of the README succeeds.
- Release checklist of `13` §7 ticked; `v1.0.0` tagged.
Owner checks
- Read `docs/walkthrough/` and run the demo once from the script (see section 7).

## 5. Scope tiers and cut order (unchanged from the original)

- **MUST:** phone lookup and normalisation, report submission, status engine, register and login with roles, OTP (console), moderation queue, appeals, privacy rules, tests, CI, live deployment.
- **SHOULD:** email, social and URL identifiers and impersonation tags, Merchant Shield, tag-first reviews, masked feed, analytics.
- **COULD:** B2B keys and bulk check, evidence uploads, reporter reputation, Chichewa labels, QR for the merchant link, CSV export.

Cut order when time or limits bite: COULD, then analytics, then reviews, then email/social/URL (keep phone and impersonation tags), then the merchant document step. Never cut: normalisation tests, the independence rule and its scenarios, the audit trigger, auth tests, privacy rules, CI, deployment. Every cut is a row in `docs/decisions.md`.

With chats the time pressure is lower than in the learner plan, so the cut order is a fallback for platform limits and review capacity, not a default. COULD items stay closed until G4 and need the owner's yes.

## 6. Risks (updated)

| Risk | Effect | Mitigation |
|---|---|---|
| Chats drift from the spec or each other | rework, inconsistent UI | spec hashes, contract-first, path ownership, reviewer rule, UI protocol, gates |
| Reviewer chat shares the author's blind spot | defects reach `main` | reviewer is a different chat; wave 6 reviewers wrote none of the code; guards for mechanical rules |
| Tests written to match the code | green but wrong | tests derive from `03`, `04`, `07`; scenario tables come from the spec; reviewer mutation check |
| Two chats change the same file | merge pain | lane ownership, one-line registries, small PRs, rebase before PR |
| Two chats start the same task | duplicated work, conflicting PRs | a task is claimed by pushing its branch and opening a draft PR; `status.py --ready` hides claimed tasks; a chat stops if the branch exists |
| Owner setup late (accounts, keys) | wave 3 and 7 blocked | setup guide ordered by the wave that needs each item; waves 0 to 2 need no hosted account |
| Free platform asks for a card or lowers limits | no deployment | V1, V4 findings at QA-01 and QA-02; fallback host named in `06` §3 |
| Phone number rules unknown | wrong normalisation | I-1 confirmed before G0; cases in a shared file both stacks test |
| Version drift (Next.js, Tailwind, Zod, TanStack Query majors) | chats use outdated APIs | exact pins, `docs/VERSIONS.md`, rule to read installed-version docs |
| Owner cannot explain code written by chats | weak defence | wave 8 walkthrough pack, owner checks at each gate, demo script |
| Legal exposure from real data | project-ending | CON-04, masking, demo notice, lawyer questions list |

## 7. Calendar targets (proposal, not a schedule)

Dates assume the Squad profile (four chats) and a daily owner review. They move if reviews are slower; the gates do not move. The original final defence is Sun 7 Feb 2027, so the plan keeps a week of slack after G8 for the owner to read, run and ask questions.

| Gate | Target |
|---|---|
| G0 | Sat 12 Dec 2026 (needs owner setup S-1 to S-10 by Fri 11 Dec) |
| G1 | Wed 16 Dec |
| G2 | Mon 21 Dec |
| G3 | Sun 27 Dec (needs S-11 to S-13 by Tue 22 Dec) |
| G4 | Sat 2 Jan 2027 |
| G5 | Wed 6 Jan |
| G6 | Sun 17 Jan |
| G7 | Sun 24 Jan (needs S-14 to S-19 by Fri 15 Jan) |
| G8 | Sun 31 Jan |

## 8. What was removed from the original plan and why

| Removed | Reason |
|---|---|
| Tutor Rule, sandbox drills, `/start-day` and the other learner commands, `14-PROGRESS`, NOTES-as-learning-log | chats write the code; progress comes from git, not a diary |
| Day blocks with hours, light days, slip rules in hours | not meaningful for chats; replaced by dependency order and gates |
| Individual exams, remedial rule, teach-back, explain-back, partner-slice questions | replaced by automated gates and independent review; the owner's understanding is served by the wave 8 walkthrough |
| Two-person split `15` and per-person deployments (D12, D13) | one owner, lanes instead; one deployment (decision X11) |

Everything else in the original specs applies as written.
