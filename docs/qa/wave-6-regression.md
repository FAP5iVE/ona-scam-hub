# Wave 6 main-branch regression

1 Jan 2027. Three consecutive runs of `python scripts/check --scratch-db ona_w6_main_check` passed on published `main` at `04986a9c99bb446992e5c9a252a97d7e8f4d1ad0`. Every run used Python 3.12.16, Node 24.24.0, PostgreSQL 18.7 on loopback, the pinned Playwright Chromium, and a fresh disposable database rebuild from the synthetic seed.

| Check | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- |
| Repository, credential-pattern and tooling checks | Pass | Pass | Pass |
| Database rebuild, seed and SQL tests | Pass | Pass | Pass |
| Backend lint, format, types, tests and coverage floors | Pass | Pass | Pass |
| Frontend types, lint, format, unit tests, build and browser tests | Pass | Pass | Pass |
| OpenAPI and fixture coverage | Pass | Pass | Pass |

This evidence covers the tested revision. QA-14 acceptance remains gated by QA-06, and G6 remains open.
