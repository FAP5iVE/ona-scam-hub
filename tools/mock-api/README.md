# Fixture API

Use Node 24 from the repository root. The optional port defaults to 4010 and the server listens only on IPv4 loopback.

```sh
node tools/mock-api/server.ts 4010
```

The server reads the JSON-formatted OpenAPI document and fixture files at startup. Use the operation's method and path under `/api/v1`. Without `X-Mock-Case` it selects `success.json`. It does not validate credentials, send messages or persist writes.

```sh
curl -i http://127.0.0.1:4010/api/v1/health
curl -i -X POST -H 'X-Mock-Case: rate_limited' http://127.0.0.1:4010/api/v1/lookup
```

For a local Next.js test, set `API_BASE_URL` to `http://127.0.0.1:4010`, `APP_ENV` to `test` and `NEXT_PUBLIC_SITE_URL` to the exact browser origin, including port. The proxy forwards case selection only to a local API in test mode. The lookup error returns HTTP 429 and a 30-second retry delay.

The proxy never trusts forwarded addresses on loopback. On Vercel it maps a single platform-provided `x-vercel-forwarded-for` address to `X-Forwarded-For` and adds the server's `X-Proxy-Auth`. BP-04 must verify the credential before using the address. Without that pair the API uses its peer address.
