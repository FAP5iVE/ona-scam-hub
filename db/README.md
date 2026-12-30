# PostgreSQL checks

Use Python 3.12 and PostgreSQL 16 or newer with contrib installed. Run commands
from the repository root. Use only synthetic rows in a disposable local
database owned by your test role. Give concurrent workers separate databases.

## Rebuild and run the suite

Set `TEST_DATABASE_URL` in the ignored root `.env` to your local test database.
Keep `DATABASE_URL` pointed at a different development database. Use the exact
test database name in place of `ona_test` below. The check drops and recreates
that database. It refuses a different name or a remote address.

```sh
python scripts/check --lane DB --scratch-db ona_test
```

The check applies each migration in order, runs the development seed when
present and calls `python scripts/dbtool.py test`. It also runs the repository
guards and contract checks. Run it twice to check a clean rebuild.

For direct `dbtool` commands, set the process variable `DATABASE_URL` to the
disposable local test connection first. Direct commands use that variable,
even when `TEST_DATABASE_URL` is set. Check the target before rebuilding.

```sh
python scripts/dbtool.py rebuild --seed
python scripts/dbtool.py status
python scripts/dbtool.py test
```

Set `IDENTIFIER_HMAC_KEY` for the synthetic development seed. The query-count suite uses that seed. Use the plain `rebuild` command when only the schema is needed.

`status` checks migration filenames and byte hashes against the ledger.
Add a numbered migration for a schema change. Keep applied files unchanged.

## Run one file

Use the same rebuilt scratch database and an existing local PostgreSQL password
file or the password prompt. Supply your own local test role and database name.

```sh
psql -X -h localhost -U ona_local -d ona_test -v ON_ERROR_STOP=1 -qAt -f db/tests/extensions.sql
```

Read each line. A false assertion prints `FAIL:` even when psql exits zero.
Use the suite command for a failing process exit code.

## Writing a check

Place each SQL suite directly under `db/tests/`. The runner executes files in
filename order with `ON_ERROR_STOP=1` and checks for lines starting with
`FAIL`. Return one row per assertion. Keep changes inside a transaction and
roll them back. Catch only the expected errors for negative cases and verify
which constraint rejected the row.

```sql
BEGIN;
SELECT CASE WHEN current_setting('server_version_num')::integer >= 160000
    THEN 'PASS: supported PostgreSQL version'
    ELSE 'FAIL: unsupported PostgreSQL version' END;
ROLLBACK;
```

## Folder map

| Folder | Contents |
| --- | --- |
| `migrations/` | Forward SQL files and their final ledger inserts |
| `tests/` | SQL assertions, including invalid writes and trigger behavior |
| `seed/` | Synthetic datasets when available. Bulk data stays local and outside tests |
| `queries/` | Query exercises and performance probes |
| `scripts/` | PowerShell wrapper for the development rebuild |

## Scale exercise

Use a fresh disposable local benchmark database. Point `DATABASE_URL` at it
and set `IDENTIFIER_HMAC_KEY` in the local environment for the seed and
queries. Keep the benchmark database separate from the ordinary test database.
The bulk fixture needs an empty identifiers table and is refused in CI, in
test mode and on remote targets.

```sh
python scripts/dbtool.py rebuild
python scripts/dbtool.py seed --bulk
psql -X -v ON_ERROR_STOP=1 -f db/queries/c_scale.sql
python scripts/dbtool.py drop
```

Configure your normal local psql connection environment to point to the same
benchmark database before running the query file. The plans exercise the
existing exact lookup index, the new feed and queue indexes, and the internal
website similarity search. See the [PostgreSQL 18 measurements](../docs/perf/db-evidence.md).

## Schema diagram

After applying the migrations, point `DATABASE_URL` at a local database and run
`python scripts/erd.py`. It reads PostgreSQL's catalog and updates the
[Mermaid diagram](../docs/erd/erd-v1.md) with the current tables, keys and foreign
key deletion rules. The script reads schema metadata only.
