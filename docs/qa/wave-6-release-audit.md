# Wave 6 release audit

QA-11 · 1 Jan 2027. Verified locally on Node 24.24.0 and Python 3.12.16. No deployed service was exercised.

| Check | Evidence |
| --- | --- |
| Browser headers and cookies | The existing `security-headers`, `auth-routes`, `admin-proxy` and `proxy` test files passed in the 108-test frontend selection. They exercise CSP, framing restrictions, hosted and local cookie flags, and same-origin enforcement before forwarding writes. |
| CORS | The backend platform tests passed with an empty origin list, including the check that a foreign origin receives no CORS allowance. |
| Database tooling | All 16 database-tool tests passed. The tests cover the isolated remote URL source, rejection of remote destructive commands and bulk seeds, and omission of credentials from diagnostics. The remote seed selects `demo_seed.sql`. |
| Python dependencies | `python -m pip_audit` found zero known vulnerabilities in the installed pinned runtime and development environment. |
| Frontend dependencies | The first full `npm audit` found two moderate advisories in development-only transitive packages. The lockfile now uses `minimatch` 11.0.33 and `@isaacs/nonrecursive-glob-match` 1.1.15 at the affected nodes. A clean `npm ci` and the full lockfile audit passed with zero known vulnerabilities. Direct dependency pins are unchanged. |
| Credential patterns | Scanned 1,078 distinct blobs reachable through all local Git refs with the repository's credential patterns. The five matches came from the historical `.env.example` in `14679615`: two loopback database examples and three development-only example settings. The current template leaves all five blank. No provider credential was identified, and the current tree scan passed. |

These checks establish the tested repository and dependency state. A separate release task verifies the deployed headers and settings.
