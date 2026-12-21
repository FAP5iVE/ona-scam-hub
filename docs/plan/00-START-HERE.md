# Ona Scam Hub: start here

“Ona kaye usanatumize”: see the risk before you send. People in Malawi can check an identifier before sending mobile money, report an attempt, or appeal a listing. The project uses synthetic data only pending review by a Malawian lawyer.

## Running the team

Give the [coordinator](08-AGENT-PROMPTS.md) the outcome and scope. It checks the current wave, claims ready tasks, and starts agents concurrently when their paths and dependencies allow it. Builders own their task; an agent who did not write the change reviews it. The coordinator integrates reviewed work locally. Ask the owner when a missing input changes a product decision; do not guess or stop unrelated work.

For example, after G0 passes, a database agent can start DB-01 while backend and frontend platform agents start BP-01 and FP-01. BC-01 waits for BP-01 and ARC-08. Opening another agent does not bypass a dependency.

| Document | Use it for |
|---|---|
| [Agent rules](01-AGENT-RULES.md) | Authority order, privacy, change requests and definition of done |
| [Roadmap](02-ROADMAP.md) | Waves, gates G0–G8, critical path and scope cuts |
| [Implementation plan](03-IMPLEMENTATION-PLAN.md) | Task IDs, dependencies, paths and acceptance checks |
| [Work structure](04-WORK-STRUCTURE.md) | Lane ownership, parallel execution, local integration and review |
| [UI direction](05-UI-DIRECTION.md) | Mobile layouts, pinned wording and accessibility |
| [Stack and constraints](06-STACK-AND-CONSTRAINTS.md) | Approved tools, services and configuration |
| [Decisions delta](07-DECISIONS-DELTA.md) | Owner inputs, defaults and resolved conflicts |
| [Agent prompts](08-AGENT-PROMPTS.md) | Instructions for coordinating, building, reviewing and handing off work |

The owner also keeps two local guides: `OWNER-SETUP-GUIDE.md` and `HOW-TO-RUN-THE-AGENTS.md`. Neither is required in a fresh clone.

## Which specifications count

The owner authorized a replacement baseline for the unavailable original specs. The [product rules](../spec/03-PRODUCT-RULES.md), [database spec](../spec/04-DB-SPEC.md), [backend spec](../spec/06-BACKEND-SPEC.md), [API contract](../spec/07-API-CONTRACT.md), [frontend spec](../spec/09-FRONTEND-SPEC.md) and [quality/security/deploy spec](../spec/13-QUALITY-SECURITY-DEPLOY.md) now govern implementation. Their [hashes](../spec/SPEC-HASHES.txt) identify the new baseline, not the originals. [CR-001](../change-requests/CR-001-missing-original-specs.md) preserves the history. The [decision log](../decisions.md) replaces the unavailable original decisions file (12).

See [architecture](../ARCHITECTURE.md) for the request path, [contributing](../CONTRIBUTING.md) for local checks and review, and the [UI pattern registry](../ui/patterns.md) for component ownership.

The original calendar, learner exercises, two-person split and tracker are retired. Progress comes from reviewed local Git history and gate checks, not from dates or a manually edited checklist.
