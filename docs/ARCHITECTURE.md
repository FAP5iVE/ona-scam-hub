# Architecture

The browser renders the Next.js application. It sends API requests to the same-site Next.js backend-for-frontend (BFF); the BFF forwards allowed requests to FastAPI, which reads and writes PostgreSQL through repositories. The browser never receives an API token or connects directly to FastAPI or PostgreSQL.

```mermaid
flowchart LR
    Browser -->|same-site request| BFF[Next.js BFF]
    BFF -->|authenticated server request| API[FastAPI]
    API --> Services
    Services --> Repositories
    Repositories --> Database[(PostgreSQL)]
    BFF -. local fixture mode .-> Mock[Fixture server]
```

The [HTTP contract](spec/07-API-CONTRACT.md) owns wire shapes and roles. The [database spec](spec/04-DB-SPEC.md) owns migrations and row integrity. The [product rules](spec/03-PRODUCT-RULES.md) own what a risk status means and what can be public. The fixture server is planned; not all application routes are implemented. For the synthetic demo, the hosting plan is documented in the [stack](plan/06-STACK-AND-CONSTRAINTS.md).

The FastAPI lifespan starts the database pool in the background and closes it on shutdown. Routes that change data use the `Transaction` dependency so the database commits before the response starts. The dependency sets the request ID in the audit session. Authentication code can set the actor once it resolves the user.

Liveness returns HTTP 200 even while the database is down. Its probe has a two-second deadline and reports the latest applied migration, when available. Readiness returns HTTP 503 while the pool cannot serve requests or the migration ledger is missing or empty.

From `backend`, start the API with `uvicorn app.main:create_app --factory --no-proxy-headers`. The flag preserves the immediate peer address for FastAPI. FastAPI only accepts `X-Forwarded-For` with one IP literal and a matching `X-Proxy-Auth` credential (DX-6). The authenticated BFF can forward a single canonical UUID v4 in `X-Request-ID`. FastAPI generates an ID when that header is missing or fails validation.

For the Render repository root, use the start command in the [Wave 3 deployment runbook](DEPLOY.md) so the API can read the shared copy.
