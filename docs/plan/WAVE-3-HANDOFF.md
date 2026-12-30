# Wave 3 handoff

Wave 3 began from the reconciled Wave 2 checkpoint at `30490cd`. The owner requested implementation to start while formal G2 acceptance was open. The [roadmap](02-ROADMAP.md#4-gates) records the G2 evidence and owner checks. Use [the Wave 2 handoff](WAVE-2-HANDOFF.md) for the seeded database and platform notes.

G2 was recorded on `main` at `a17941b` after owner review and the automated checks. The Wave 3 checkpoint includes that commit. Its public lookup, masked feed and account report views use the FastAPI routes when `API_BASE_URL` points to the API. The Playwright suite uses the fixture transport for independent browser checks. The Next.js request entry point applies the session guard and CSP nonce together.

The owner will deploy the verified commit from `checkpoint/wave-three` to both Render and Vercel using the [deployment runbook](../DEPLOY.md). QA-01 and QA-02 stay open until the two live health checks pass and the findings required by their [task cards](03-IMPLEMENTATION-PLAN.md) are recorded. G3 also requires the owner to open both live health URLs and review those findings.

Use the [Wave 3 MVP evidence](../qa/wave-3-mvp.md) to reproduce the twelve API scenarios. To verify the combined candidate on a disposable local database, run `python scripts/check --scratch-db <database>` with its matching `TEST_DATABASE_URL`.
