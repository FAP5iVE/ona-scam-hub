# Wave 6 privacy and masking review

1 Jan 2027. QA-07 candidate based on `c6b1772`, the G5 commit on GitHub `main`. Review scope follows [product rules §7–9](../spec/03-PRODUCT-RULES.md#7-public-privacy-and-masking) and [quality spec §2](../spec/13-QUALITY-SECURITY-DEPLOY.md#2-checks-and-evidence).

The contract suite scans fixtures and live response bodies for all 13 public OpenAPI operations and the three report operations. It checks nested fields and canonical synthetic phone values. The three trusted FastAPI session operations retain their documented top-level bearer fields under strict schema validation. QA-03 already exercises the browser session boundary separately and verifies that the browser cannot read the session cookies from script.

| Coverage | Evidence |
| --- | --- |
| Lookup | Real requests exercised all four public states. The backend tests confirmed that lookup omits report metadata below HIGH_RISK. |
| Reports | Backend tests verified masked receipts, a narrow field set and reporter-scoped history. The recursive scan also covers the receipt, history and retraction fixture and live bodies. |
| Feed | Backend tests checked the exact phone, email, social and website masks across cursor pages and confirmed that raw values and a pending identifier stay out of the response. |
| Merchants and reviews | Backend tests exercised public profiles, approved and pending review comments, and reviewer identity exclusion. The response scan covers the public merchant profile and review list. |

On Python 3.12 and PostgreSQL 18.7, `python scripts/qa04.py --scratch-db <unused-local-db>` captured 50 responses across all 43 operations. All 393 contract checks passed with the privacy scan enabled. The focused backend lookup, feed, reports, merchants and reviews suites passed all 24 tests. Frontend type checking, ESLint and Prettier passed. No leak was observed in the checked responses. Independent review checked route coverage and passed all 342 fixture tests.
