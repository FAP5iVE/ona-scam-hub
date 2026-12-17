"""Run repository SQL through psql without exposing connection credentials."""

from __future__ import annotations

import argparse
import ipaddress
import os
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
LEDGER_BLOCKER = "Migration tracking requires the original DB spec §1 (CR-001)."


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

    migrations = sorted((root / "db" / "migrations").glob("*.sql"))
    if args.command == "apply" or (migrations and args.command in {"rebuild", "status"}):
        raise DbtoolError(LEDGER_BLOCKER)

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
            sys.stdout.write("Database rebuilt. No migrations found.\n")
        else:
            sys.stdout.write("Database dropped.\n")
    elif args.command == "seed":
        seed_name = "demo_seed.sql" if args.remote else "dev_seed.sql"
        seed_dir = root / "db" / "seed"
        seed = seed_dir / ("bulk_1m.sql" if args.bulk else seed_name)
        if not seed.is_file():
            raise DbtoolError(f"Seed file {seed.name} does not exist.")
        key = values.get("IDENTIFIER_HMAC_KEY")
        if not key:
            raise DbtoolError("Set IDENTIFIER_HMAC_KEY for the seed.")
        psql.run(
            psql.database,
            ["-f", "-", "-f", str(seed)],
            f"Seed {seed.name}",
            stdin="\\getenv identifier_hmac_key IDENTIFIER_HMAC_KEY\n",
            extra_env={"IDENTIFIER_HMAC_KEY": key},
        )
        sys.stdout.write(f"Seed applied: {seed.name}\n")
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
        sys.stdout.write(f"PostgreSQL {major} is reachable. No migrations found.\n")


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
    args = parser.parse_args(argv)
    try:
        run_command(args, ROOT, os.environ)
    except DbtoolError as error:
        sys.stderr.write(f"dbtool: {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
