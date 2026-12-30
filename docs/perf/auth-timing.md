# Wave 3 invalid-login timing

On 30 Dec 2026, the local integration run used Python 3.12 and PostgreSQL 18 with a synthetic account and an unused synthetic phone. It measured the login service, including the local database transaction and Argon2id verification. The comparison alternated which case ran first and discarded two warm-up pairs. Both cases returned `invalid_credentials`.

| Case | Samples | Median | Middle half |
| --- | ---: | ---: | ---: |
| Unknown phone | 20 | 53.0 ms | 50.0–53.8 ms |
| Wrong password | 20 | 52.9 ms | 49.8–59.3 ms |

Use a disposable local PostgreSQL database. The test fixture **drops and rebuilds** the named database. From the repository root with the project Python environment active, set `TEST_DATABASE_URL` to that database and run:

```sh
cd backend
ENV=test DATABASE_URL="$TEST_DATABASE_URL" python -m pytest -q -s tests/integration/login_timing.py
```

This records one local baseline. The focused [rate-limit integration tests](../../backend/tests/integration/test_rate_limit.py) separately check the API's request budgets, rejection response and reset.
