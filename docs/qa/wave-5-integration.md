# Wave 5 browser integration

Use the pinned Python and frontend dependencies, Playwright Chromium and a local PostgreSQL server with `pgcrypto` and `pg_trgm`. Build the current frontend with `npm run build` from `frontend` before running the browser checks.

Set `TEST_DATABASE_URL` to a loopback connection whose database name is unused and whose role can create a database. Run from the repository root.

```sh
python scripts/qa03.py --scratch-db ona_qa03
```

Each run executes the lookup, account, report and feed journeys and the appeal, merchant and moderation journeys in separate passes. The axe scans likewise separate public routes, reporter and merchant routes, and moderator and admin routes. Each pass gets independent rate-limit counters. It creates the named database, applies the migrations, seeds it, waits for the real backend's readiness endpoint, and removes the database afterward. The private console file gives the browser tests access to the synthetic OTP and is deleted with the other temporary files. Use a separate database name for each concurrent runner.

Run the same journeys against the fixture server with `npm exec --offline -- playwright test` from `frontend`. Fixture mode also runs the earlier browser checks.

## Verification

On 31 Dec 2026, all 10 shared tests passed in each of two consecutive runs against local FastAPI and PostgreSQL 18.7. Each run included axe scans at 360 and 1,024 CSS pixels. The full fixture suite passed all 37 tests, including the 10 shared tests. The production Next.js build ran on Node.js 24.24.0. The backend used Python 3.12.16, and both suites used Playwright 1.66.1 with its pinned Chromium 161.0.8219.4.

The database safety check refused to run against an existing database, and the marker row in that database remained intact. The scratch database was absent after both real runs completed.
