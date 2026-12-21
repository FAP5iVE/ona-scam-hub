# 06 · Backend specification

This is the owner-authorized replacement for the missing original (CR-001). It carries forward the surviving task cards, stack register and decisions. The settings format, Wave 1 health response and error hierarchy below are new baseline decisions, not recovered text. Product behavior and the HTTP contract are defined in [03](03-PRODUCT-RULES.md) and [07](07-API-CONTRACT.md).

## 1. Runtime and dependencies

Use Python 3.12, FastAPI with Pydantic v2, and psycopg v3 with raw PostgreSQL. Pin direct runtime dependencies in `backend/requirements.txt` and direct tooling in `backend/requirements-dev.txt`; the latter includes the former with `-r requirements.txt`. Use only the [dependency register](../DEPENDENCIES.md). Do not install PostgreSQL, run migrations, or connect to the database when Python imports the app. Application code does not use an ORM, implicit global connection, or HTTP types below the API boundary.

Use `backend` as the Python tooling working directory and `app.main:create_app --factory` as the Uvicorn entry point. Ruff checks and formats, mypy requires annotations for `app/` definitions, and pytest discovers tests below `tests/`. Coverage uses branch measurement and the gates in [13 §3](13-QUALITY-SECURITY-DEPLOY.md#3-validation-and-coverage).

## 2. Package layout and app startup

| Path in `backend/` | Responsibility |
|---|---|
| `app/config.py` | Typed startup settings, no module-level settings instance |
| `app/logging_config.py` | `configure_logging`, JSON formatter and `request_id` context variable |
| `app/main.py` | `create_app`, lifespan, the `/api/v1` router prefix and global HTTP plumbing |
| `app/exceptions.py` | Domain exceptions; no FastAPI imports |
| `app/db/database.py`, `app/db/session_context.py` | Pool, transactions and transaction-local audit fields |
| `app/api/deps.py`, `app/api/routers/` | Request dependencies and HTTP routes; router registry in `api/routers/__init__.py` |
| `app/schemas/` | Pydantic request and response shapes; public response models use `extra="forbid"` |
| `app/domain/` | Enums, pure rules, normalization, lookup keys and status copy |
| `app/services/`, `app/repositories/` | Use cases and transactions; named SQL and typed row results, respectively |
| `app/security/` | Password, token and OTP primitives; standard libraries only where applicable |
| `app/cursor.py`, `app/settings_cache.py` | Opaque keyset cursors and cached database settings |
| `tests/` | Unit tests and isolated API/database integration tests |

BP-01 creates the package entry points, typed settings, logging and health route. `create_app()` validates settings and configures logging, then returns an app without a pool. `GET /api/v1/health` returns HTTP 200 with exactly `{"status":"ok"}` and a server-generated `X-Request-ID` with valid startup configuration; the request never queries PostgreSQL. BP-04 installs the shared lifespan, dependency and exception plumbing. BP-06 extends health and adds readiness according to [07 §2](07-API-CONTRACT.md#2-health-lookup-and-references). Do not bend the Wave 1 route to mimic a database check.

Structured logging emits one JSON object per line with UTC `timestamp`, `level`, `logger`, `message`, and `request_id` (null outside a request); use the context variable for correlation. `configure_logging()` replaces its own prior handler rather than stacking handlers. Configure Uvicorn to avoid a second raw access log in deployed runs. Log stable event names and allow-listed metadata only; exceptions, request bodies, URLs with query strings, credentials, identifiers, tokens and raw addresses are not log fields. BP-04 generates a server request ID when none is supplied by the trusted proxy; reject or replace unsuitable supplied values and clear the context when the request ends. Carry the same ID in the response and safe error envelope.

## 3. Services, domain and database adapter

Routers validate through schemas, call services and map results to explicit public response models. Repositories translate database failures into domain exceptions, not HTTP exceptions. A service that mutates more than one table receives one transaction for all of its writes. Do not commit mid-use case. Protect check-then-write operations with a database constraint or an atomic statement or lock, and test with two connections. Raw SQL takes `%(name)s` bindings; use `%%` for a literal percent in parameterized statements. Use allow-listed identifiers when SQL object names cannot be parameters.

`Database` in BP-02 owns a psycopg `AsyncConnectionPool` built with `open=False`, `min_size=1`, `max_size=DB_POOL_MAX` and a health check on checkout. Use a 15-second driver connection timeout and a 30-second acquisition timeout as the initial local/demo settings. Explicit `open()` and `close()` are awaited by the lifespan once that exists. `connection()` and `transaction()` are async context managers; an exception in `transaction()` rolls back and returns the connection to the pool. Set `app.actor_id` and `app.request_id` only in a transaction with `SELECT set_config(%(name)s, %(value)s, true)`; pass audit setting names from fixed constants. Pool checkout must recover stale connections without replaying side-effecting queries.

`BaseRepository[T]` maps rows through `class_row`, has `fetch_one`, `fetch_all`, `execute_returning`, and translates unique violations to `ConflictError`, foreign-key violations to `NotFoundError` or `ConflictError` according to caller context, and check violations to `ValidationDomainError`. The settings helper caches for 60 seconds, uses an injectable monotonic clock and reads decisions from `app_settings`; it does not turn an unavailable setting into a new policy. Cursor decoding validates type, version, sort tuple and integrity before querying. Clients cannot use cursors across different list operations or filters.

Keep enum values consistent with [03](03-PRODUCT-RULES.md), [04](04-DB-SPEC.md), and the contract: user roles `reporter`, `merchant`, `moderator`, `admin`; identifier types `phone`, `email`, `social`, `website`; stored identifier states `UNKNOWN`, `PENDING_REVIEW`, `HIGH_RISK`, `UNDER_APPEAL`, `DELISTED`. A lookup with no row or a delisted row also returns public `UNKNOWN`. Do not duplicate enum literals in services. `normalize(type, raw)` returns a `NormalizedIdentifier` with its type and canonical value or raises `ValidationDomainError` with a stable reason. BC-01 implements four normalizers from the product rules and shares fixtures with the frontend. Lookup keys use the established HMAC-SHA-256 library over UTF-8 `lowercase_type:canonical_value` as pinned by the product rule and fixture; database parity uses pgcrypto and the same synthetic key. Key output is exactly 32 bytes. The canonical value and keyed digest never cross into public response models.

Set the trusted client IP in `api/deps.py` only if `X-Proxy-Auth` matches `PROXY_SHARED_SECRET` in constant time and the authenticated proxy sent one syntactically valid address. Otherwise use the immediate peer address. Do not trust arbitrary forwarded headers. Rate limits, claim expiry, Argon2 and token durations use [DX-8 and DX-9](../decisions.md); limits are enforced transactionally through database counters. Public message text comes from the shared copy file through `status_copy.py`. Do not embed user-facing policy text in domain exceptions.

## 4. Settings

Read the root `.env` (resolved relative to the repository, not the working directory) and process environment through `pydantic-settings`; process values win. Ignore unrelated keys in the shared dotenv and treat blank values as absent. Tests can provide settings programmatically and disable dotenv. Validate once per factory/lifespan, expose the typed settings through an app dependency, and never print the full settings or raw validation input. Startup failures list setting names and safe reasons only.

| Name | Type and rule |
|---|---|
| `DATABASE_URL` | Required secret PostgreSQL URL (`postgresql` or `postgres`); validate structure but do not connect to it in BP-01 |
| `IDENTIFIER_HMAC_KEY`, `JWT_SECRET`, `PROXY_SHARED_SECRET` | Required distinct nonempty secret values, never included in the settings representation or startup errors |
| `ENV` | Required: `dev`, `test`, `demo` or `prod` |
| `LOG_LEVEL` | Case-insensitive `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`; default `INFO` |
| `OTP_SENDER` | `console` only in `dev`, `test`, or `demo`; defaults to `console` there, unset for `prod`. No production sender is defined |
| `ACCESS_TOKEN_TTL_MINUTES`, `REFRESH_TOKEN_TTL_DAYS` | Positive integers, default 15 and 14 respectively |
| `DB_POOL_MAX` | Positive integer, default 5 |
| `CORS_ORIGINS` | JSON list of explicit `http`/`https` origins without path, query, or wildcard; defaults to `[]` |

`TEST_DATABASE_URL` is read by test setup, not used as a runtime fallback. The application never reads `REMOTE_DATABASE_URL` or a frontend environment setting. Use separate database names and credentials for development and integration checks. See the [environment register](../plan/06-STACK-AND-CONSTRAINTS.md#4-environment-variables-key) for host-specific assignments.

## 5. Domain errors

`DomainError` carries `code`, safe `message`, `http_status` and optional structured details. An operation can set a finer code only when the contract lists it. Details may include `field` and `reason`, not a rejected value. Router exception handlers in BP-04 use the envelope `{"error":{"code":...,"message":...,"request_id":...,"details":...}}`; omit `details` when absent. Report unexpected failures as the contract's generic 500 and disclose no stack trace.

| Type | HTTP | Default code |
|---|---:|---|
| `ValidationDomainError` | 422 | `validation_error` |
| `AuthenticationError` | 401 | `auth_invalid` |
| `AuthorizationError` | 403 | `forbidden` |
| `NotFoundError` | 404 | `not_found` |
| `ConflictError` | 409 | `conflict` |
| `BusinessRuleError` | 409 | `conflict` |
| `RateLimitError` | 429 | `rate_limited` |
| `UnavailableError` | 503 | `unavailable` |

Return the contract's exact operation-specific status and code when it differs from a class default. Authentication checks never distinguish an unknown account from a wrong secret in the public response. Stable error fields, route authorization, proxy trust, transaction rollback and private-field exclusion get direct tests. A consciously deferred feature has no placeholder endpoint claiming success.
