# Contributing locally

1. Read the [start guide](plan/00-START-HERE.md), then the [task card](plan/03-IMPLEMENTATION-PLAN.md) and cited specs. `python scripts/status.py --ready` shows unclaimed tasks whose recorded prerequisites are complete; use `--wave` or `--lane` to narrow it.
2. Branch from the approved local `main` revision and use a separate worktree for a concurrent writer. Do not copy another worker's `.env` or use their test database. Keep example files blank and use synthetic fixtures only.
3. In a Python 3.12 virtual environment, install the pinned check tools with `python -m pip install -r scripts/requirements-checks.txt`. Run `python scripts/check --lane <code>` and the card's own checks. Database checks require an explicitly named disposable local database and matching `TEST_DATABASE_URL`. Run `python scripts/gate.py 0 --scratch-db <database>` for the automated Wave 0 checks.
4. Have someone who did not author the change inspect the exact candidate and record the base, commit, changed files, test output and verdict. Use `python scripts/local_review.py` to verify that a trusted local approval matches the candidate. Use a `Task:` trailer only for a completed and verified card. Publishing and merging are separate actions.

## Wave 0 on the owner's machine

Keep an existing root `.env`. Use [.env.example](../.env.example) to check names. The process environment takes precedence. Never paste a connection string or a secret into a report. Use separate local databases and logins for development and tests.

Run these from the repository root with Python 3.12, Node 24 and local PostgreSQL 16 or newer with contrib. Use PostgreSQL 18 to match CI. The doctor creates and removes a temporary database. The gate drops and rebuilds the database named by `--scratch-db`. Use `ona_test` only if it is disposable, belongs to you and matches the last part of your local `TEST_DATABASE_URL`.

```sh
python -m pip install -r scripts/requirements-checks.txt
python scripts/doctor.py
python scripts/gate.py 0 --scratch-db ona_test
python scripts/status.py --wave 0
```

The automated run can pass on a candidate branch. Before formal acceptance, verify all ten reviewed cards on local `main` and the recorded deliberate failures. Confirm S-1 through S-10 against the private setup guide and check [I-1 through I-3](decisions.md#4-missing-items-and-owner-inputs). The guide stays outside Git. The owner flag is an attestation. The script cannot inspect private setup work.

Once confirmed, run `python scripts/gate.py 0 --scratch-db ona_test --confirm-owner-checks` on clean local `main`. Only after success may the coordinator record a local commit with a `Gate: G0` trailer. Check `python scripts/status.py --wave 1 --ready` for the first assignments. Running checks never creates a commit.

## Hosted settings for the first synthetic deployment

Wave 3 cards QA-01 and QA-02 require separate authorization. Leave hosted settings empty during Wave 0. Keep the development file on your machine. Never import it wholesale into a host. See the [key register](plan/06-STACK-AND-CONSTRAINTS.md#4-environment-variables-key) for the local defaults.

| Where | What to set when authorized |
|---|---|
| Neon, Connect | Select the demo database and role. Turn pooling off and keep TLS enabled. Use the direct connection string for Render. Keep the migration connection only in the owner's ignored `.env.remote` under `REMOTE_DATABASE_URL`. |
| Render, service → Environment | Set `DATABASE_URL` to the Neon direct URL. Generate independent random values for `IDENTIFIER_HMAC_KEY`, `JWT_SECRET` and `PROXY_SHARED_SECRET` in a password manager. Use at least 32 random bytes each. Set `ENV=demo`, `LOG_LEVEL=INFO`, `OTP_SENDER=console`, `CORS_ORIGINS=[]` and `DB_POOL_MAX=5`. |
| Vercel, project → Settings → Environment Variables | Scope the demo to its intended deployment environment. Set server-only `API_BASE_URL` to the Render HTTPS origin, `APP_ENV=demo`, and `PROXY_SHARED_SECRET` to the same demo proxy value as Render. Set `NEXT_PUBLIC_SITE_URL` to the canonical Vercel HTTPS origin. This is the only public setting. |
| Both servers | Align token lifetimes with KEY-09 and KEY-10. Use `ACCESS_TOKEN_TTL_MINUTES=15` and `REFRESH_TOKEN_TTL_DAYS=14`. |
| Local tests or CI only | `TEST_DATABASE_URL` points to a disposable local database. The manual workflow provisions its own PostgreSQL service. No hosted credentials are needed. |

Keep preview credentials separate. Never give Vercel a database URL, JWT signing secret or identifier key. After an authorized deployment, check Render health at `/api/v1/health`, redeploy Vercel after setting its variables and verify health through the BFF. Use synthetic data only.
