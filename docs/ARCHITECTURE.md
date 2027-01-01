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

## Appendix · QA-04 real response comparison

On 1 Jan 2027, a local FastAPI server in test mode on Python 3.12.16 with seeded PostgreSQL 18.7 returned 50 comparison responses across all 43 operations in OpenAPI v1.0.0. The run exercised every declared success status, including the empty and populated moderation queue, all four queue claim kinds and all four public lookup statuses. The disabled evidence endpoint returned the documented authenticated `404 not_found`. The contract check passed 393 tests, including 50 live response comparisons and the live operation and status inventory.

The comparison pairs real responses with their existing fixtures and checks the declared status, strict frontend Zod schema, and fixture field names and value types. Zod enforces required fields and permits contract-defined optional fields to be absent. A nonempty fixture array requires a nonempty live array. Lookup and claim responses must also match the fixture discriminator. Healthy liveness uses the `database_ready` fixture. A newly verified shop with zero reviews legitimately returned a null average during exploration. The numeric-average fixture was compared against a reviewed seeded shop with the same state as the fixture. No unexplained differences remained.

Set `TEST_DATABASE_URL` to an unused loopback database and install the pinned backend and frontend packages. Run from the repository root.

```sh
python scripts/qa04.py --scratch-db ona_qa04
```

The runner seeds its own disposable database, records the real responses in a private temporary directory and compares them with Vitest. It replaces nonempty bearer strings with inert text for schema validation. The capture and synthetic console OTPs are deleted afterward, along with the runner's database.
