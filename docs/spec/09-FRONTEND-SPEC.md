# 09 · Frontend specification

This is the authorized replacement, not a copy of the unavailable original. It carries forward the surviving [task cards](../plan/03-IMPLEMENTATION-PLAN.md), [UI direction](../plan/05-UI-DIRECTION.md), [stack constraints](../plan/06-STACK-AND-CONSTRAINTS.md) and [decisions](../decisions.md). The exact route group placement, cookie settings and new copy below are decisions of this baseline. The [API contract](07-API-CONTRACT.md) owns the HTTP wire shapes and the [product rules](03-PRODUCT-RULES.md) own access and risk policy.

## 1. Stack and rendering

Use Node.js 24 LTS, Next.js App Router with `src/`, React, strict TypeScript and Tailwind. Use Zod for boundary validation and TanStack Query for browser server state. Do not add a UI kit, CSS-in-JS, global state manager, form library, chart library or icon library. Pin exact versions and commit the lockfile; document the installed versions in `docs/VERSIONS.md`. Use ESLint, Prettier, Vitest, Testing Library and Playwright Chromium with axe.

Default to Server Components. Use Client Components only for interactivity or browser state. Keep components no larger in scope than their role; discover and reuse existing ones through the pattern registry. Build against contract fixtures and the mock before testing the same flows against the real backend.

## 2. Browser and backend boundary

All browser requests go to the Next.js origin. Server Components read through the server-only API client; Client Components use the same-origin BFF. The BFF calls the configured backend origin and API version; the browser cannot select that origin. Approved API operations are allow-listed by method and path. The BFF preserves the contract status, body and relevant headers for public and authenticated non-session responses, including `Retry-After` and the request ID. Never forward upstream `Set-Cookie`, authorization or internal proxy headers to a browser. Session routes consume token-bearing responses on the server and return only the safe session summary.

Validate the exact site origin on state-changing requests before forwarding. Forward the request ID and only a client address obtained from the trusted hosting boundary, with the server-side proxy authentication from DX-6. Do not trust a browser-supplied client address or proxy credential. Leave enough upstream timeout for the documented cold start and show the four-second wake notice while the request is pending. Do not log request payloads or tokens. Browser-side debugging includes no unmasked identifier, cookie or token.

| Environment name | Exposure and use |
|---|---|
| `API_BASE_URL` | Server only. Backend origin; use a local API or the fixture mock in tests. |
| `PROXY_SHARED_SECRET` | Server only. Required when the outgoing BFF request asserts a trusted client address. |
| `ACCESS_TOKEN_TTL_MINUTES` | Optional server setting, default 15; cookie expiry cannot exceed the upstream token's expiry. |
| `NEXT_PUBLIC_SITE_URL` | Public canonical site origin, not the backend. Used for same-origin checks and public metadata links. |
| `APP_ENV` | Server-side deployment mode: `dev`, `test`, `demo` or `prod`. Only `demo` shows the demo banner. |

Keep raw lookup and appeal input in local form state, sending it in a request body only. Do not place it in URLs, query keys, metadata, analytics, browser storage, static pages or generated fixtures. Do not eagerly prefetch protected identity data. Private responses are uncached; private material may appear in the authorized moderation view only as needed to evaluate the claim.

## 3. File map

All routes use `page.tsx` and BFF handlers use `route.ts`. Route groups organize code and are not URL segments. Install and configure Next.js, TypeScript, ESLint, Prettier, Vitest and Playwright at the frontend root, with a names-only `.env.example`. Place unit/component suites under `frontend/tests/` and browser suites under `frontend/e2e/`.

```text
frontend/src/
  app/
    layout.tsx, globals.css, error.tsx, not-found.tsx
    (public)/
      page.tsx
      feed/, how-it-works/, privacy/, terms/, appeal/, m/[slug]/
    (auth)/login/, register/, verify-phone/
    (account)/account/, report/
    (merchant)/merchant/onboard/, merchant/dashboard/, merchant/verification/
    (mod)/mod/
    (admin)/admin/, admin/audit/
    %5Fkit/
    api/proxy/[...path]/
    api/auth/login/, api/auth/register/, api/auth/logout/
  components/
    layout/, ui/, status/, lookup/, report/, account/, auth/
    feed/, appeal/, merchant/, review/, moderation/, admin/
  lib/
    api/server.ts, api/client.ts, api/errors.ts, api/types.ts
    auth/cookies.ts, auth/session.ts
    schemas/common.ts, identifier.ts, report.ts, auth.ts, merchant.ts, review.ts, appeal.ts, moderation.ts
    query/provider.tsx, query/keys.ts
    copy.ts, format.ts, constants.ts
  proxy.ts
```

Use the request entry filename supported by the pinned version: `proxy.ts` for Next.js 16, `middleware.ts` for an earlier version that requires it, never both. Place this file under `src/` alongside `app/`. The escaped `%5Fkit` segment maps to `/_kit` without making an App Router private directory. Keep palette and sizing tokens in `app/globals.css`; expose them through the Tailwind theme.

## 4. Data, forms and session

- Match the OpenAPI operation for every request. Parse JSON responses and error envelopes at runtime with strict Zod objects; reject unknown keys, including inside nested objects. `lib/api/types.ts` contains only types inferred from schemas. Match the contract's HTTP status and stable error code, not arbitrary message content. Treat malformed responses as generic errors. A contract-defined empty response does not enter the JSON parser.
- Lookup is a mutation; its response schema discriminates on `status`. Client normalization must pass the same synthetic fixture cases as the backend. Validate controlled forms with `safeParse` at blur and submit where applicable. Keep an invalid field's value in the form, associate its error text, and prevent duplicate submits. Do not persist report descriptions in browser storage.
- Create one QueryClient per browser session; never share a server QueryClient across requests. Assign query keys in `lib/query/keys.ts`: `["tags", kind]`, `["brands"]`, `["feed", filters]`, `["session"]`, `["reports", "mine"]`, `["appeals", "mine"]`, `["merchants", "mine"]`, `["merchants", slug]`, `["reviews", slug]`, `["moderation", "counts"]`, `["admin", "summary"]`, `["admin", "audit", filters]`. Filters are allow-listed values, never free text or identifiers. Use page parameters for cursors instead of copying them into base keys. Do not retry mutations automatically. Cancel and clear private queries after logout or a role change, and clear claim data after a moderation decision or expiry.
- Keep `ona_at` and `ona_rt` as host-only HttpOnly cookies, `SameSite=Lax`, `Path=/`, no `Domain` attribute. Set `Secure` for hosted `demo` and `prod`; plain HTTP cookies are permitted only for local `dev` and `test`. Use the upstream lifetime capped by the configured maximum (15 minutes for access and 14 days for refresh by default). Clear both with their same path and expiry zero. Do not issue tokens in response bodies to the browser. The safe session summary is `{id, role, phone_verified}`.
- Guard protected views with the server session, allow only same-origin relative return paths from the known route map, and let the backend enforce every role on every operation. For an expired access token with a refresh cookie, refresh once through the BFF, rotate both cookies and retry the original request once only when the upstream rejected it before performing the operation. On failure clear both cookies and private client state; logout requests backend revocation and clears the local session regardless of the backend's availability. Never replay a request in an ambiguous network failure.

## 5. Routes and states

| Route | Audience and required behavior |
|---|---|
| `/` | Public lookup. Idle, validation error, pending, slow wake, one of four results, retry countdown and generic error. No raw value in links. |
| `/feed` | Public masked recent flags. Render first page on the server, then explicit Load more with cursor; show empty, loading, end and error states without scroll-triggered fetching. |
| `/how-it-works` | Public explanation of risk signals, limits and appeal; source product rules, not invented claims. |
| `/privacy`, `/terms` | Public plain-language drafts. Mark both “Draft, pending review by a Malawian lawyer”. |
| `/login`, `/register`, `/verify-phone` | Account flow; show uniform login failure, OTP validation, wrong/expired/locked states, and resend cooldown. |
| `/report` | Authorized reporter; require verification according to the product rules. Show tag and channel selection, no-names guidance, validation, pending, success and stable server-code errors. |
| `/account` | Signed-in account; show masked own reports, status and retract confirmation; undo optimistic changes if retraction fails. |
| `/appeal` | Start, code, reason, submitted and disposition steps. Protect authenticated operations as required by the API. Handle listed/not listed, existing appeal, cooldown, wrong/expired code and generic failure without echoing the input. |
| `/merchant/onboard`, `/merchant/dashboard`, `/merchant/verification` | Merchant views; profile, phone proof, submission and verification state; recover a safe step on reload. |
| `/m/[slug]` | Public merchant page. Unknown slug is 404. Use server-rendered, public-only metadata; a merchant badge never hides a phone warning. Offer review and reply controls only when authorized by the API. |
| `/mod` | Moderators per product access rules; queue counts, claim, review, decision note, empty queue, claim expiry and decision conflict. |
| `/admin`, `/admin/audit` | Admin only. Aggregates, audit filters/cursors, and confirmation before role changes. |
| `/_kit` | Component review page in `APP_ENV=dev` only. Return 404 in all other modes. |

Fetch routes have a loading UI sized to the final layout and a recoverable error state. Each empty or error state states the next available action; no raw stack traces, payloads, or user input in error copy. If present, render the safe request ID separately as a reference for the user. For HTTP 429, source countdown seconds from a valid `Retry-After` value; do not guess a duration if the header is absent or invalid.

## 6. Status and identifier presentation

Use the API's pinned `message` as the status text, and show the pinned caution underneath. The component registry lists `StatusBanner`, `TagChip`, `MaskedValue` and `CarrierBadge`. `MaskedValue` displays only the masked value supplied by the API; carrier is a secondary hint, not evidence of identity.

| API status | Presentation |
|---|---|
| `UNKNOWN` | Neutral info; never green, never “safe”, no tags, dates or count. |
| `PENDING_REVIEW` | Clock and amber text; no tags, dates or count. |
| `HIGH_RISK` | Warning triangle and risk treatment; show the returned tags and last flagged date, never infer additional risk data. The API may include an eligible report count; v1 result presentation does not require it. |
| `UNDER_APPEAL` | Clock or info and appeal treatment; no tags, dates or count. |

No public `DELISTED` response: the backend maps that internal status to `UNKNOWN`. Link “How this works” to the contract's local help URL, and show “Is this your number?” only when `appeal_available` and its safe local link are present. Neither link carries the raw lookup value. Never display a merchant verification badge in the lookup result.

## 7. Visual and copy rules

Apply [UI direction](../plan/05-UI-DIRECTION.md) for tokens, typography, spacing, interaction, copy and reviews. The primary result or action is first in reading order. Lookup uses the exact compact button label “Check” recorded in that document's lookup pattern. Keep strings in `copy.ts` and add new components to the shared pattern registry rather than introducing page-local variants of existing primitives. A client boundary must not receive server configuration, cookies or token material as props.

## 8. Accessibility and browser safety

Target WCAG 2.2 AA. Use semantic controls, labels and landmarks, one `h1` per page, a skip link, visible focus and a predictable tab order. Announce a submitted status once, focus the error summary after an invalid submit and associate field errors using `aria-describedby`. Use text and an icon in addition to status color. Enable keyboard-only interaction, 200 percent zoom and a 320 px no-horizontal-scroll layout, except tables with a scoped scroll region. Check the token contrast thresholds in the UI direction.

Set frontend security headers per [quality and deployment](13-QUALITY-SECURITY-DEPLOY.md) and FP-09: nonce-based CSP, no MIME sniffing, referrer and feature policies, frame protection, and HSTS only in hosted modes. Use text rendering for untrusted values, never raw HTML.

## 9. Pinned wording

The keys and values below are copied exactly to the flat object in `shared/public-copy.json`. The first nine strings are newly authored for this replacement; `cold_start` and `demo_notice` are carried forward verbatim from UI direction §3. Put counts, request IDs and retry durations outside the pinned text. The backend uses the four status values in lookup responses; the frontend imports the shared strings through `copy.ts`.

| Key | Exact value |
|---|---|
| `UNKNOWN` | No public reports meet our warning criteria for this identifier. |
| `PENDING_REVIEW` | Reports about this identifier are being reviewed. |
| `HIGH_RISK` | This identifier was reported by several independent accounts. |
| `UNDER_APPEAL` | A warning for this identifier is being reviewed on appeal. |
| `caution` | Ona Scam Hub cannot tell you whether it is safe to send money. Confirm who you are paying before you send. |
| `report_success` | Report received. We will review it. |
| `rate_limit` | Too many requests. Wait and try again. |
| `auth_failure` | Log in failed. Check your details and try again. |
| `generic_error` | Something went wrong. Try again. |
| `cold_start` | The server is waking up. This can take up to a minute. |
| `demo_notice` | Demo with synthetic data. No real reports. |

## 10. Verification

Run typecheck, lint, format, unit/component tests and the browser smoke check. Validate all success/error fixtures for implemented operations, reject a response with an extra private field, and run the same normalization cases in both stacks. BFF tests verify allow-listing, same-origin requirements, request IDs, rate-limit headers, response parsing and session expiry. Verify tokens are absent from response bodies, `document.cookie`, browser storage and request URLs.

Run the journeys in QA-03 against the mock and twice against the real, seeded local stack: lookup statuses; register, verify and log in; independent reports change the warning; appeal; merchant verification and review; moderation decision; axe on each top-level page; no full identifiers in feed responses. The UI reviewer checks 360 px and 1024 px and records keyboard and zoom behavior with the UI direction checklist. A mocked journey is not a substitute for the real-stack gate.
