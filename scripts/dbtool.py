"""Run repository SQL through psql without exposing connection credentials."""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from doctor import POSTGRES_MIN_MAJOR, POSTGRES_WANTED_MAJOR, read_env_file

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_DATABASES = {"postgres", "template0", "template1"}
URL_OPTIONS = {
    "sslmode": "PGSSLMODE",
    "channel_binding": "PGCHANNELBINDING",
    "connect_timeout": "PGCONNECT_TIMEOUT",
}
MIGRATION_NAME = re.compile(r"([0-9]{3})_[a-z0-9]+(?:_[a-z0-9]+)*\.sql")


class DbtoolError(Exception):
    pass


@dataclass(frozen=True)
class Target:
    database: str
    host: str
    port: str
    user: str
    password: str
    options: dict[str, str]


@dataclass(frozen=True)
class Migration:
    version: int
    filename: str
    sha256: str
    sql: str


def load_migrations(root: Path) -> list[Migration]:
    migrations = []
    for version, path in enumerate(sorted((root / "db/migrations").glob("*.sql")), 1):
        match = MIGRATION_NAME.fullmatch(path.name)
        if not match or int(match[1]) != version or path.is_symlink():
            raise DbtoolError(f"Invalid or out-of-order migration filename: {path.name}.")
        try:
            contents = path.read_bytes()
            sql = contents.decode("utf-8")
        except (OSError, UnicodeError):
            raise DbtoolError(f"Cannot read migration {path.name} as UTF-8.") from None
        migrations.append(Migration(version, path.name, hashlib.sha256(contents).hexdigest(), sql))
    return migrations


def from_url(url: str) -> Target:
    try:
        parts = urlsplit(url)
        host = unquote(parts.hostname or "localhost")
        port = str(parts.port or 5432)
        pairs = parse_qsl(parts.query, strict_parsing=True, keep_blank_values=True)
    except ValueError:
        raise DbtoolError("Use a valid PostgreSQL URL with one host and a database.") from None
    if (
        parts.scheme not in {"postgresql", "postgres"}
        or "," in host
        or parts.fragment
        or len(dict(pairs)) != len(pairs)
        or any(option not in URL_OPTIONS for option, _ in pairs)
    ):
        raise DbtoolError(
            "Use a PostgreSQL URL with one host and only sslmode, channel_binding "
            "or connect_timeout options."
        )
    return Target(
        unquote(parts.path.removeprefix("/")),
        host,
        port,
        unquote(parts.username or ""),
        unquote(parts.password or ""),
        {URL_OPTIONS[option]: value for option, value in pairs},
    )


def is_local_host(host: str) -> bool:
    if "," in host:
        return False
    if host.lower() == "localhost" or host.startswith("/"):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def load_values(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        return read_env_file(path)
    except (OSError, UnicodeError):
        raise DbtoolError(f"Cannot read {path.name}.") from None


def select_target(
    root: Path, environment: Mapping[str, str], remote: bool
) -> tuple[Target, dict[str, str]]:
    if remote:
        values = dict(environment)
        url = load_values(root / ".env.remote").get("REMOTE_DATABASE_URL")
        if not url:
            raise DbtoolError("REMOTE_DATABASE_URL must be set in .env.remote (KEY-16).")
        target = from_url(url)
    else:
        values = load_values(root / ".env") | dict(environment)
        if values.get("DATABASE_URL"):
            target = from_url(values["DATABASE_URL"])
        else:
            target = Target(
                values.get("DB_NAME", ""),
                values.get("PGHOST") or "localhost",
                values.get("PGPORT") or "5432",
                values.get("PGUSER", ""),
                values.get("PGPASSWORD", ""),
                {},
            )
        if not is_local_host(target.host):
            raise DbtoolError("A non-local database requires --remote and .env.remote.")

    if not target.database or any(
        not field.isprintable()
        for field in (target.database, target.host, target.port, target.user, target.password)
        if field
    ):
        raise DbtoolError("Set DB_NAME or use a PostgreSQL URL with a valid database name.")
    return target, values


class Psql:
    def __init__(self, target: Target, environment: Mapping[str, str]):
        executable = shutil.which("psql", path=environment.get("PATH"))
        if executable is None:
            raise DbtoolError("psql is not on PATH (ENV-04).")
        self.args = [executable, "-X", "-w", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1"]
        # A service definition or host-address override could bypass target selection.
        self.environment = {
            key: value for key, value in environment.items() if not key.upper().startswith("PG")
        }
        self.environment.update(
            PGHOST=target.host,
            PGPORT=target.port,
            PGUSER=target.user,
            PGPASSWORD=target.password,
            PGCONNECT_TIMEOUT="10",
        )
        self.environment.update(target.options)
        self.database = target.database

    def run(
        self,
        database: str,
        args: list[str],
        action: str,
        *,
        stdin: str = "",
        extra_env: Mapping[str, str] | None = None,
    ) -> str:
        environment = self.environment | {"PGDATABASE": database}
        if extra_env:
            environment.update(extra_env)
        try:
            completed = subprocess.run(
                self.args + args,
                input=stdin,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                env=environment,
                check=False,
            )
        except OSError:
            raise DbtoolError("Cannot start psql.") from None
        if completed.returncode:
            # Driver errors and SQL diagnostics can contain secret values.
            raise DbtoolError(f"{action} failed (psql exit {completed.returncode}).")
        return completed.stdout

    def check_version(self, database: str) -> int:
        reported = self.run(database, ["-c", "SHOW server_version_num"], "Connection check")
        version = reported.strip()
        if not version.isdecimal():
            raise DbtoolError("PostgreSQL did not report a server version.")
        major = int(version) // 10000
        if major < POSTGRES_MIN_MAJOR:
            raise DbtoolError(f"PostgreSQL {POSTGRES_MIN_MAJOR} or newer is required (DX-15).")
        if major < POSTGRES_WANTED_MAJOR:
            sys.stderr.write(f"Warning: PostgreSQL {major}; CI uses {POSTGRES_WANTED_MAJOR}.\n")
        return major


def applied_count(psql: Psql, migrations: list[Migration]) -> int:
    output = psql.run(
        psql.database, ["-f", "-"], "Read migration ledger",
        stdin=(
            "SELECT to_regclass('public.schema_migrations') IS NOT NULL AS ledger_exists \\gset\n"
            "\\if :ledger_exists\n"
            "SELECT COALESCE(json_agg(json_build_array(version, filename, sha256) "
            "ORDER BY version), '[]'::json) FROM public.schema_migrations;\n"
            "\\else\nSELECT '[]';\n\\endif\n"
        ),
    )
    try:
        rows = json.loads(output)
    except ValueError:
        raise DbtoolError("PostgreSQL did not return a valid migration ledger.") from None
    expected = [[migration.version, migration.filename, migration.sha256] for migration in migrations]
    if not isinstance(rows, list) or rows != expected[:len(rows)]:
        raise DbtoolError("Migration ledger does not match the checkout; restore the applied files.")
    return len(rows)


def apply_migration(psql: Psql, migration: Migration) -> None:
    psql.run(
        psql.database,
        ["--single-transaction", "-v", f"migration_version={migration.version}",
         "-v", f"migration_filename={migration.filename}",
         "-v", f"migration_sha256={migration.sha256}", "-f", "-"],
        f"Apply {migration.filename}",
        stdin=(
            "SELECT pg_advisory_xact_lock(8614219);\n"
            + migration.sql
            + "\nSELECT 1 / (EXISTS (SELECT 1 FROM public.schema_migrations "
            "WHERE version = :'migration_version'::integer AND filename = :'migration_filename' "
            "AND sha256 = :'migration_sha256'))::integer;\n"
        ),
    )
    sys.stdout.write(f"Migration applied: {migration.filename}\n")


def apply_seed(psql: Psql, path: Path, values: Mapping[str, str]) -> None:
    if not path.is_file():
        raise DbtoolError(f"Seed file {path.name} does not exist.")
    key = values.get("IDENTIFIER_HMAC_KEY")
    if not key:
        raise DbtoolError("Set IDENTIFIER_HMAC_KEY for the seed.")
    psql.run(
        psql.database,
        ["-f", "-", "-f", str(path)],
        f"Seed {path.name}",
        stdin="\\getenv identifier_hmac_key IDENTIFIER_HMAC_KEY\n",
        extra_env={"IDENTIFIER_HMAC_KEY": key},
    )
    sys.stdout.write(f"Seed applied: {path.name}\n")


def run_command(
    args: argparse.Namespace, root: Path, environment: Mapping[str, str]
) -> None:
    if args.remote and args.bulk:
        raise DbtoolError("Bulk seeds cannot run remotely (CON-14).")
    if args.remote and args.command in {"rebuild", "drop", "test"}:
        raise DbtoolError(f"{args.command} is only available for local databases.")
    target, values = select_target(root, environment, args.remote)
    if args.bulk and (values.get("CI") or values.get("ENV") == "test"):
        raise DbtoolError("Bulk seeds cannot run in CI or tests (CON-14).")

    migrations = load_migrations(root) if args.command in {"apply", "rebuild", "status"} else []
    selected = None
    if args.command == "rebuild" and args.seed:
        if not (root / "db/seed/dev_seed.sql").is_file() or not values.get("IDENTIFIER_HMAC_KEY"):
            raise DbtoolError("Rebuild with --seed requires dev_seed.sql and IDENTIFIER_HMAC_KEY.")
    if args.command == "apply":
        allowed = (root / "db/migrations").resolve()
        if args.file.parent != Path(".") and args.file.resolve().parent != allowed:
            raise DbtoolError("Apply accepts only an SQL file under db/migrations.")
        selected = next((migration for migration in migrations if migration.filename == args.file.name), None)
        if selected is None:
            raise DbtoolError("Apply accepts only a migration in this checkout.")

    maintenance = args.command in {"rebuild", "drop"}
    if maintenance and target.database in SYSTEM_DATABASES:
        raise DbtoolError("Cannot rebuild or drop a PostgreSQL system database.")
    psql = Psql(target, environment)
    major = psql.check_version("postgres" if maintenance else psql.database)
    if maintenance:
        database_arg = ["-v", f"db_name={psql.database}"]
        psql.run(
            "postgres", database_arg, "Drop database",
            stdin='DROP DATABASE IF EXISTS :"db_name";\n',
        )
        if args.command == "rebuild":
            psql.run(
                "postgres", database_arg, "Create database",
                stdin='CREATE DATABASE :"db_name";\n',
            )
            for migration in migrations:
                apply_migration(psql, migration)
            sys.stdout.write(f"Database rebuilt through migration {len(migrations):03d}.\n")
            if args.seed:
                apply_seed(psql, root / "db/seed/dev_seed.sql", values)
        else:
            sys.stdout.write("Database dropped.\n")
    elif selected is not None:
        applied = applied_count(psql, migrations)
        if selected.version <= applied:
            sys.stdout.write(f"Migration already applied: {selected.filename}\n")
        elif selected.version == applied + 1:
            apply_migration(psql, selected)
        else:
            raise DbtoolError("Apply the earlier migrations first.")
    elif args.command == "seed":
        seed_name = "demo_seed.sql" if args.remote else "dev_seed.sql"
        seed_dir = root / "db" / "seed"
        seed = seed_dir / ("bulk_1m.sql" if args.bulk else seed_name)
        apply_seed(psql, seed, values)
    elif args.command == "test":
        fail_count = 0
        for test in sorted((root / "db" / "tests").glob("*.sql")):
            output = psql.run(psql.database, ["-f", str(test)], f"SQL test {test.name}")
            if any(line.startswith("FAIL") for line in output.splitlines()):
                sys.stderr.write(f"FAIL: {test.name}\n")
                fail_count += 1
            else:
                sys.stdout.write(f"PASS: {test.name}\n")
        if fail_count:
            raise DbtoolError(f"{fail_count} SQL test file(s) reported a failure.")
    else:
        applied = applied_count(psql, migrations)
        sys.stdout.write(f"PostgreSQL {major} is reachable. {applied}/{len(migrations)} migrations applied.\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote", action="store_true")
    parser.set_defaults(bulk=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("rebuild", "apply", "seed", "test", "drop", "status"):
        command = commands.add_parser(name)
        command.add_argument("--remote", action="store_true", default=argparse.SUPPRESS)
        if name == "apply":
            command.add_argument("file", type=Path)
        if name == "seed":
            command.add_argument("--bulk", action="store_true")
        if name == "rebuild":
            command.add_argument("--seed", action="store_true", help="apply the synthetic development seed")
    args = parser.parse_args(argv)
    try:
        run_command(args, ROOT, os.environ)
    except DbtoolError as error:
        sys.stderr.write(f"dbtool: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
