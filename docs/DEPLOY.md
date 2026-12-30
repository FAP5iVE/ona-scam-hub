# Wave 3 synthetic demo deployment

The owner deploys from the verified commit on `checkpoint/wave-three`. The Render API and Vercel site use the same checkpoint. Use a dedicated synthetic Neon database and keep all secrets in the existing deployment settings or a local ignored configuration as described below.

## Neon and Render

1. Put the direct migration URL in the local, ignored `.env.remote` under `REMOTE_DATABASE_URL`. Use the synthetic database. Verify its PostgreSQL version and extension availability before migration. The migration tool checks prior hashes and applies files in order.
2. Apply the numbered SQL files and check the ledger from the repository root. Use the same `IDENTIFIER_HMAC_KEY` as Render if you load the synthetic smoke seed. Supply it through the local process environment.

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
3. In Render select the Wave 3 checkpoint. Use Python 3.12 from the repository root so the API can read `shared/public-copy.json`. Build with `pip install -r backend/requirements.txt` and start with `uvicorn app.main:create_app --factory --app-dir backend --no-proxy-headers --host 0.0.0.0 --port $PORT`.
4. Set `ENV=demo`, `LOG_LEVEL=INFO`, `DATABASE_URL`, `IDENTIFIER_HMAC_KEY`, `JWT_SECRET`, and `PROXY_SHARED_SECRET` in Render. Demo mode uses the console sender for synthetic verification. Leave `CORS_ORIGINS` empty unless a documented integration requires otherwise. Confirm the API's `/api/v1/health` returns database `up` and the migration version. Confirm `/api/v1/ready` returns `{"status":"ready"}`.

## Vercel

1. Select the same Wave 3 commit in Vercel, use `frontend` as Root Directory, and allow the build to include the shared source outside that directory. Use Node.js 24. [Vercel build settings](https://vercel.com/docs/builds/configure-a-build)
2. Set `APP_ENV=demo`, `API_BASE_URL=https://ona-scam-hub.onrender.com`, and `NEXT_PUBLIC_SITE_URL=https://ona-scam-hub.vercel.app`. Set the same `PROXY_SHARED_SECRET` that Render uses as a server-only variable.
3. Open `/health` and `/api/health` on Vercel. The page should report the same migration version as Render, and the JSON route should return HTTP 200 with database `up`.

## G3 evidence

On 30 Dec 2026 the observed Render health request returned HTTP 200 with only `{"status":"ok"}` and readiness returned HTTP 404. Vercel served the public page, while its existing health proxy returned HTTP 503. These observations predate the Wave 3 redeploy.

After deployment, record the deployed commit, migration version, extensions, configured regions, measured round trips and wake times, and the direct-versus-pooled connection result. The owner confirms any payment-card prompt, the Python version shown on Render, and the Vercel plan and seat arrangement. Open both live health URLs for G3 acceptance. The provider policies explain general plan behavior separately from the measurements on this deployment. [Render Free](https://render.com/docs/free) · [Neon connection pooling](https://neon.com/docs/connect/connection-pooling) · [Vercel Hobby terms](https://vercel.com/legal/terms)
