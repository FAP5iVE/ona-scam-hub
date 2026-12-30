# Report concurrency checks

Use Python 3.12, the pinned backend dependencies and a disposable local PostgreSQL database. Set `TEST_DATABASE_URL` to that database before rebuilding from the project root with the synthetic seed.

```sh
ENV=test DATABASE_URL="$TEST_DATABASE_URL" python scripts/dbtool.py rebuild --seed
ENV=test DATABASE_URL="$TEST_DATABASE_URL" python -m db.tests.race_claim --scratch-db ona_test
```

Substitute the actual test database name for `ona_test`. The script uses two connections. The first holds its claim transaction open while the second claims another row. Both claims roll back before the next pair. The status checks restore the original report count and leave the synthetic audit history intact.

## PostgreSQL 18 evidence

```text
PASS: 20/20 concurrent queue pairs claimed different rows
PASS: unlocked cached counts stored 3 while 4 reporters were visible
PASS: the second writer waited and recompute stored all 4 reporters
```

Both writers started with two eligible reports. In the unlocked example each counted its own new report before the other committed and calculated three. The second writer then stored its old calculation even though four reports were visible. In the serialized case the second connection demonstrably waited for the identifier lock, inserted after the first transaction committed and recomputed from all four reports.
