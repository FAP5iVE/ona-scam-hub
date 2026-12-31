# Wave 3 synthetic demo deployment

Deploy the same verified commit to Render and Vercel. Use `main` if both services auto-deploy from it. Use a dedicated synthetic Neon database and keep all secrets in the existing deployment settings or a local ignored configuration as described below.

## Neon and Render

Point Render at the branch with the deployment script. Leave Render's Root Directory blank so the build and start commands can read `backend/`, `db/`, and `shared/`.

| Render setting | Value |
|---|---|
| Build Command | `pip install -r backend/requirements.txt` |
| Start Command | `python scripts/migrate_neon.py && uvicorn app.main:create_app --factory --app-dir backend --no-proxy-headers --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/api/v1/ready` |

Set `ENV=demo` and `DATABASE_URL` to the dedicated Neon PostgreSQL 18 demo database. Use the full connection URL from Neon with TLS required. If the runtime URL is pooled, also set `NEON_MIGRATION_URL` to the direct URL for the same endpoint and database. A direct runtime URL can be shared for the demo if its role can create tables and extensions. With separate roles, the runtime role needs access to the migration ledger and the application tables it uses.

Keep `IDENTIFIER_HMAC_KEY`, `JWT_SECRET`, and `PROXY_SHARED_SECRET` in Render's environment. Set `LOG_LEVEL=INFO` and leave `CORS_ORIGINS` empty unless an integration requires it.

Render applies pending migrations on startup, verifies the ledger and launches the API only after success. Subsequent restarts already at the deployed schema version apply zero migrations. Check the Render logs for `Neon schema ready through 014`, then confirm `/api/v1/health` shows database `up` and migration version `14`. Readiness should return `{"status":"ready"}`.

### Manual migration and optional smoke seed

The migration command applies schema only. For a manual deployment or the separate synthetic smoke seed, set `REMOTE_DATABASE_URL` in the ignored `.env.remote`. Use the same `IDENTIFIER_HMAC_KEY` as Render in the local process environment when running the seed. Keep both values private.

```powershell
Get-ChildItem db/migrations/*.sql | Sort-Object Name | ForEach-Object {
  python scripts/dbtool.py apply --remote $_.FullName
  if ($LASTEXITCODE -ne 0) { throw "Migration failed" }
}
python scripts/dbtool.py status --remote
if ($LASTEXITCODE -ne 0) { throw "Migration ledger check failed" }
python scripts/dbtool.py seed --remote
if ($LASTEXITCODE -ne 0) { throw "Synthetic seed failed" }
```

The hosted seed only creates the `hosted-smoke.example.test` identifier. The local development seed and bulk performance data are for local use.

## Vercel

1. Select the same deployed commit in Vercel, use `frontend` as Root Directory, and allow the build to include the shared source outside that directory. Use Node.js 24. [Vercel build settings](https://vercel.com/docs/builds/configure-a-build)
2. Set `APP_ENV=demo`, `API_BASE_URL=https://ona-scam-hub.onrender.com`, and `NEXT_PUBLIC_SITE_URL=https://ona-scam-hub.vercel.app`. Set the same `PROXY_SHARED_SECRET` that Render uses as a server-only variable.
3. Open `/health` and `/api/health` on Vercel. The page should report the same migration version as Render, and the JSON route should return HTTP 200 with database `up`. Confirm the demo notice is visible and `/_kit` returns 404.

## G3 evidence

On 30 Dec 2026 Render health returned HTTP 200 with only `{"status":"ok"}`, readiness returned HTTP 404, and the Vercel health proxy returned HTTP 503.

On 31 Dec 2026 at 02:15 CAT, public checks returned the following results. Elapsed times are from a single check after the services had already been reached.

| Public check | Result | Elapsed |
| --- | --- | ---: |
| [Render API health](https://ona-scam-hub.onrender.com/api/v1/health) | HTTP 200, database up, migration 14 | 2.67 s |
| [Render API readiness](https://ona-scam-hub.onrender.com/api/v1/ready) | HTTP 200, ready | 2.67 s |
| [Vercel BFF health](https://ona-scam-hub.vercel.app/api/health) | HTTP 200, database up, migration 14 | 3.98 s |
| [Vercel public health page](https://ona-scam-hub.vercel.app/health) | HTTP 200, schema version 14 displayed | 4.07 s |
| [Vercel homepage](https://ona-scam-hub.vercel.app/) | HTTP 200, synthetic-only notice displayed | 3.46 s |
| [Vercel development kit](https://ona-scam-hub.vercel.app/_kit) | HTTP 404 | 3.42 s |

GitHub reported a successful Vercel deployment check on `c982044`. Local verification of that commit passed all four Neon configuration tests. On a fresh local PostgreSQL 18 database, the startup migration function applied 14 migrations and applied zero on the second invocation, with all 14 ledger entries verified.

The owner reported that both live services use the current `main` commit, `c982044`, and are configured for Frankfurt. The owner reported no payment-card prompt, a successful connection with both direct and pooled Neon URLs, no noticeable wake delay, and a Vercel Hobby plan. The repository configures Python 3.12. Render's actual runtime version, Vercel access and seats, Neon region, a measured database round trip, and measured API and database wake times still need confirmation.

Migration 001 installs `pgcrypto` and `pg_trgm`. The public health responses report migration 14. To confirm both extensions directly, run this read-only query in the Neon SQL Editor on the synthetic demo database.

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('pgcrypto', 'pg_trgm')
ORDER BY extname;
```

G3 requires the owner to open both live health URLs and review these findings. [Render Free](https://render.com/docs/free) · [Neon connection pooling](https://neon.com/docs/connect/connection-pooling) · [Vercel Hobby terms](https://vercel.com/legal/terms)
