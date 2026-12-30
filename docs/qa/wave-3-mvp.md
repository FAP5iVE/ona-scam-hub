# Wave 3 API verification

Run the backend lane from an environment prepared with the pinned Python dependencies and a disposable local PostgreSQL database. Set `TEST_DATABASE_URL` to that database and use its name in the command.

```sh
python scripts/check --lane BC --scratch-db ona_w3_bc
```

The [numbered scenarios](../../backend/tests/integration/test_wave3_mvp.py) use the current API contract and local synthetic seed. They cover unknown, pending review, high risk, under appeal, delisted as unknown, report submission, verified self-report denial, duplicate denial, the daily limit, masked recent flags, retraction with status recomputation, and invalid cursors. The route-role matrix and [contract drift test](../../backend/tests/api/test_contract_drift.py) run in the same lane. Expected failures remain for operations assigned to later waves.

The focused PostgreSQL 18 run passed 52 tests with 27 expected failures. It included the numbered scenarios, the lookup, reports and feed integration tests, and the OpenAPI drift test. Statement and branch coverage reached 31 of 31 and 10 of 10 in lookup, and 77 of 78 and 21 of 22 in reports. Feed executed all 13 executable statements and has no separately counted branch arcs. Feed tests exercise both cursor paths and page boundaries.
