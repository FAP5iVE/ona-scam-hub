"""Apply the demo's forward migrations before Render starts the API."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Mapping

import psycopg
from dbtool import ROOT, DbtoolError, Migration, Target, from_url, load_migrations
from doctor import POSTGRES_WANTED_MAJOR

LEDGER_INSERT = """INSERT INTO public.schema_migrations (version, filename, sha256)
VALUES (:'migration_version'::integer, :'migration_filename', :'migration_sha256');"""


def neon_target(name: str, value: str) -> Target:
    try:
        target = from_url(value)
    except DbtoolError:
        raise DbtoolError(f"Set {name} to a valid Neon PostgreSQL URL.") from None
    if (
        not re.fullmatch(r"ep-[a-z0-9-]+(?:\.[a-z0-9-]+)*\.neon\.tech", target.host)
        or not target.database
        or not target.user
        or not target.password
        or target.options.get("PGSSLMODE")
        not in {"require", "verify-ca", "verify-full"}
    ):
        raise DbtoolError(f"{name} must name the Neon demo database and require TLS.")
    return target


def database_identity(target: Target) -> tuple[str, str, str]:
    endpoint, _, domain = target.host.partition(".")
    return endpoint.removesuffix("-pooler") + "." + domain, target.port, target.database


def deployment_targets(env: Mapping[str, str]) -> tuple[Target, Target]:
    if env.get("ENV") != "demo":
        raise DbtoolError("The Render migration command requires ENV=demo.")

    runtime = neon_target("DATABASE_URL", env.get("DATABASE_URL", ""))
    direct_url = env.get("NEON_MIGRATION_URL", "")
    migration = neon_target("NEON_MIGRATION_URL", direct_url) if direct_url else runtime
    if migration.host.split(".", 1)[0].endswith("-pooler"):
        raise DbtoolError(
            "Set NEON_MIGRATION_URL to the direct Neon endpoint for migrations."
        )
    if database_identity(runtime) != database_identity(migration):
        raise DbtoolError(
            "The migration and runtime URLs must point to the same Neon database."
        )
    return runtime, migration


def connect(target: Target) -> psycopg.Connection:
    return psycopg.connect(
        host=target.host,
        port=target.port,
        dbname=target.database,
        user=target.user,
        password=target.password,
        sslmode=target.options["PGSSLMODE"],
        channel_binding=target.options.get("PGCHANNELBINDING", "prefer"),
        connect_timeout=20,
        autocommit=True,
    )


def ledger_count(connection: psycopg.Connection, migrations: list[Migration]) -> int:
    exists = connection.execute(
        "SELECT to_regclass('public.schema_migrations') IS NOT NULL"
    ).fetchone()
    rows = (
        connection.execute(
            "SELECT version, filename, sha256 FROM public.schema_migrations ORDER BY version"
        ).fetchall()
        if exists and exists[0]
        else []
    )
    expected = [
        (migration.version, migration.filename, migration.sha256)
        for migration in migrations
    ]
    if rows != expected[: len(rows)]:
        raise DbtoolError(
            "The Neon migration ledger differs from this checkout. Restore the applied files."
        )
    return len(rows)


def apply_pending(connection: psycopg.Connection, migrations: list[Migration]) -> int:
    if not migrations:
        raise DbtoolError("No migration files were found.")
    if connection.info.server_version // 10000 < POSTGRES_WANTED_MAJOR:
        raise DbtoolError(
            f"Render deployment requires PostgreSQL {POSTGRES_WANTED_MAJOR} or newer."
        )

    with connection.transaction():
        connection.execute("SET LOCAL lock_timeout = '30s'")
        connection.execute("SET LOCAL statement_timeout = '90s'")
        # Coordinate with dbtool.py and take the lock before reading the ledger.
        connection.execute("SELECT pg_advisory_xact_lock(8614219)")
        applied = ledger_count(connection, migrations)
        for migration in migrations[applied:]:
            contents = migration.sql.rstrip()
            if not contents.endswith(LEDGER_INSERT):
                raise DbtoolError(
                    f"Invalid migration ledger insert in {migration.filename}."
                )
            try:
                connection.execute(contents.removesuffix(LEDGER_INSERT))
                connection.execute(
                    "INSERT INTO public.schema_migrations (version, filename, sha256) VALUES (%s, %s, %s)",
                    (migration.version, migration.filename, migration.sha256),
                )
            except psycopg.Error as error:
                raise DbtoolError(
                    f"Migration {migration.filename} failed ({type(error).__name__})."
                ) from None
    return len(migrations) - applied


def main() -> int:
    phase = "check Neon configuration"
    try:
        if os.environ.get("PGHOSTADDR") or os.environ.get("PGSERVICE"):
            raise DbtoolError(
                "Unset PGHOSTADDR and PGSERVICE so Render uses the configured Neon endpoint."
            )
        runtime, migration = deployment_targets(os.environ)
        migrations = load_migrations(ROOT)
        phase = "connect with DATABASE_URL"
        with connect(runtime):
            pass
        phase = "apply Neon migrations"
        with connect(migration) as connection:
            added = apply_pending(connection, migrations)
        phase = "verify the ledger through DATABASE_URL"
        with connect(runtime) as connection:
            if ledger_count(connection, migrations) != len(migrations):
                raise DbtoolError(
                    "The Render runtime role cannot see the complete migration ledger."
                )
        sys.stdout.write(
            f"Neon schema ready through {len(migrations):03d}. Applied {added} migration(s).\n"
        )
        return 0
    except DbtoolError as error:
        sys.stderr.write(f"{error}\n")
    except (psycopg.Error, OSError, ValueError) as error:
        sys.stderr.write(f"Could not {phase} ({type(error).__name__}).\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
