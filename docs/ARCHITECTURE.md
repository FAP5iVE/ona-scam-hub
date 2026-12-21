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
