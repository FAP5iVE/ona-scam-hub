# Wave 3 handoff

Wave 3 began from the reconciled Wave 2 checkpoint at `30490cd`. The owner requested implementation to start while formal G2 acceptance was open. The [roadmap](02-ROADMAP.md#4-gates) records the G2 evidence and owner checks. Use [the Wave 2 handoff](WAVE-2-HANDOFF.md) for the seeded database and platform notes.

The first worktrees cover BC-05 for backend input and response schemas, FC-03 for the fixture-backed recent-flags feed, and FP-09 for browser headers. BC-06 consumes the BC-05 schemas. FC-03 uses the fixture transport until BC-08 exposes the real feed. FA-02 must compose any route guard with the FP-09 nonce handling in the same Next.js request entry point.

QA-01 and QA-02 require the hosted accounts and explicit deployment authorization in their [task cards](03-IMPLEMENTATION-PLAN.md). Keep hosted configuration and credentials out of this integration branch.

G2 was recorded on `main` at `a17941b` after owner review and the automated checks. The Wave 3 checkpoint includes that commit and the three initial task commits. Repository, database, and production browser checks passed together. The feed uses the mock until the real BC-08 endpoint is available.
