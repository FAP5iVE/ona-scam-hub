"""Check that this machine can build and test the project.

Run it from anywhere: python scripts/doctor.py

It checks the Python and Node.js versions (ENV-02, ENV-03), psql and the
PostgreSQL server (ENV-04), that a scratch database can be created with the
pgcrypto and pg_trgm extensions, and that every required key is set. It exits
0 when nothing failed and 1 otherwise. Warnings do not fail the run.

Uses the standard library only so it works before anything is installed. It
never prints a value from .env, and it never creates a database on a host
that is not local (CON-14).
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import shutil
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple, Protocol
from urllib.parse import unquote, urlsplit

REPO_ROOT = Path(__file__).resolve().parent.parent

PYTHON_VERSION = (3, 12)
NODE_MAJOR = 24
POSTGRES_MIN_MAJOR = 16
POSTGRES_WANTED_MAJOR = 18

BACKEND_KEYS = (
    "DATABASE_URL",
    "TEST_DATABASE_URL",
    "IDENTIFIER_HMAC_KEY",
    "JWT_SECRET",
    "PROXY_SHARED_SECRET",
    "ENV",
    "LOG_LEVEL",
    "OTP_SENDER",
    "ACCESS_TOKEN_TTL_MINUTES",
    "REFRESH_TOKEN_TTL_DAYS",
)
FRONTEND_KEYS = ("API_BASE_URL", "NEXT_PUBLIC_SITE_URL", "APP_ENV")

LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1"}
EXTENSIONS = {"pgcrypto": "create extension pgcrypto", "pg_trgm": "create extension pg_trgm"}
COMMAND_TIMEOUT_SECONDS = 20

OK, WARN, FAIL = "ok", "warn", "FAIL"


class Finding(NamedTuple):
    level: str
    text: str


class Completed(NamedTuple):
    returncode: int
    stdout: str
    stderr: str


class Runner(Protocol):
    def __call__(self, args: list[str], env: Mapping[str, str], sql: str | None = None) -> Completed: ...


def run_command(args: list[str], env: Mapping[str, str], sql: str | None = None) -> Completed:
    try:
        done = subprocess.run(
            args,
            input=sql,
            env=dict(env),
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return Completed(1, "", type(error).__name__)
    return Completed(done.returncode, done.stdout, done.stderr)


def parse_version(text: str) -> tuple[int, ...] | None:
    found = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if found is None:
        return None
    return tuple(int(part) for part in found.groups() if part is not None)


def dotted(version: tuple[int, ...]) -> str:
    return ".".join(str(part) for part in version)


def check_python(version_info: tuple[int, ...]) -> Finding:
    shown = dotted(tuple(version_info[:3]))
    if tuple(version_info[:2]) == PYTHON_VERSION:
        return Finding(OK, f"Python {shown}")
    wanted = dotted(PYTHON_VERSION)
    return Finding(
        FAIL,
        f"Python {wanted}.x is required (ENV-02) but this is {shown}. "
        f"Use the project virtual environment built on {wanted}.",
    )


def check_node(runner: Runner, env: Mapping[str, str]) -> Finding:
    wanted = f"Node.js {NODE_MAJOR}.x is required (ENV-03)"
    node = shutil.which("node", path=env.get("PATH"))
    if node is None:
        return Finding(FAIL, f"{wanted} but node is not on PATH.")
    done = runner([node, "--version"], env)
    version = parse_version(done.stdout) if done.returncode == 0 else None
    if version is None:
        return Finding(FAIL, "node is on PATH but did not report a version.")
    if version[0] != NODE_MAJOR:
        return Finding(FAIL, f"{wanted} but this is {dotted(version)}.")
    return Finding(OK, f"Node.js {dotted(version)}")


def check_psql(runner: Runner, env: Mapping[str, str]) -> tuple[Finding, str | None]:
    psql = shutil.which("psql", path=env.get("PATH"))
    if psql is None:
        missing = "psql is not on PATH (ENV-04). Install the PostgreSQL client tools."
        return Finding(FAIL, missing), None
    done = runner([psql, "--version"], env)
    version = parse_version(done.stdout) if done.returncode == 0 else None
    if version is None:
        return Finding(FAIL, "psql is on PATH but did not report a version."), None
    return Finding(OK, f"psql {dotted(version)}"), psql


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def required_keys(root: Path) -> tuple[str, ...]:
    if (root / "frontend" / "package.json").exists():
        return BACKEND_KEYS + FRONTEND_KEYS
    return BACKEND_KEYS


def check_env(
    path: Path, process_env: Mapping[str, str], keys: tuple[str, ...]
) -> tuple[list[Finding], dict[str, str]]:
    values = read_env_file(path) if path.exists() else {}
    for key in keys:
        if process_env.get(key):
            values[key] = process_env[key]
    findings: list[Finding] = []
    if not path.exists():
        note = f"{path.name} not found; keys come from the process environment."
        findings.append(Finding(WARN, note))
    missing = [key for key in keys if not values.get(key)]
    for key in missing:
        findings.append(Finding(FAIL, f"{key} is not set. See .env.example."))
    if not missing:
        findings.append(Finding(OK, f"all {len(keys)} required keys are set"))
    return findings, values


class DatabaseTarget(NamedTuple):
    host: str
    port: str
    user: str
    password: str


def parse_database_url(url: str) -> DatabaseTarget | None:
    try:
        parts = urlsplit(url)
        port = str(parts.port or 5432)
    except ValueError:
        return None
    if parts.scheme not in ("postgresql", "postgres"):
        return None
    return DatabaseTarget(
        host=unquote(parts.hostname or ""),
        port=port,
        user=unquote(parts.username or ""),
        password=unquote(parts.password or ""),
    )


def is_local(target: DatabaseTarget) -> bool:
    return target.host in LOCAL_HOSTS or target.host.startswith("/")


def psql_args(psql: str, target: DatabaseTarget, database: str, scratch: str) -> list[str]:
    args = [psql, "-X", "-w", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1"]
    args += ["-p", target.port, "-d", database]
    if target.host:
        args += ["-h", target.host]
    if target.user:
        args += ["-U", target.user]
    # Variable substitution requires a script, not a single -c command.
    return args + ["-v", f"scratch={scratch}", "-f", "-"]


def server_version_finding(version_num: int) -> Finding:
    major = version_num // 10000
    shown = f"{major}.{version_num % 10000}"
    if major < POSTGRES_MIN_MAJOR:
        return Finding(
            FAIL, f"PostgreSQL server {shown} is too old; 16 or newer is required."
        )
    if major < POSTGRES_WANTED_MAJOR:
        return Finding(
            WARN,
            f"PostgreSQL server {shown} is fine locally; CI and Neon run "
            f"{POSTGRES_WANTED_MAJOR} (DX-15).",
        )
    return Finding(OK, f"PostgreSQL server {shown}")


def check_database(
    psql: str, database_url: str, runner: Runner, env: Mapping[str, str]
) -> list[Finding]:
    target = parse_database_url(database_url)
    if target is None:
        return [Finding(FAIL, "DATABASE_URL is not a postgresql:// address.")]
    if not is_local(target):
        return [
            Finding(
                FAIL,
                "DATABASE_URL is not a local host. The doctor only creates scratch "
                "databases on this machine (CON-14).",
            )
        ]

    psql_env = {key: value for key, value in env.items() if not key.upper().startswith("PG")}
    if target.password:
        psql_env["PGPASSWORD"] = target.password

    scratch = f"ona_doctor_{secrets.token_hex(4)}"

    def query(database: str, sql: str) -> Completed:
        return runner(psql_args(psql, target, database, scratch), psql_env, sql)

    reached = query("postgres", "show server_version_num")
    number = reached.stdout.strip()
    if reached.returncode != 0 or not number.isdigit():
        reason = "connection refused" if "connection refused" in reached.stderr.lower() else "check login and port"
        return [Finding(FAIL, f"cannot reach the PostgreSQL server: {reason}")]
    findings = [server_version_finding(int(number))]

    created = query("postgres", 'create database :"scratch"')
    if created.returncode != 0:
        message = "cannot create a scratch database"
        if "permission denied" in created.stderr.lower():
            message += ", check CREATEDB permission"
        elif created.stderr == "TimeoutExpired":
            message += f", psql timed out after {COMMAND_TIMEOUT_SECONDS} seconds"
        else:
            message += f", psql exited {created.returncode}"
        findings.append(Finding(FAIL, message))
        return findings
    findings.append(Finding(OK, "can create a scratch database"))
    try:
        for extension, statement in EXTENSIONS.items():
            made = query(scratch, statement)
            if made.returncode == 0:
                findings.append(Finding(OK, f"extension {extension} can be created"))
            else:
                text = f"extension {extension} cannot be created"
                findings.append(Finding(FAIL, text))
    finally:
        cleanup = 'drop database if exists :"scratch" with (force)'
        if query("postgres", cleanup).returncode and query("postgres", cleanup).returncode:
            text = f"scratch database {scratch} was left behind; drop it by hand."
            findings.append(Finding(WARN, text))
    return findings


def run_checks(
    root: Path, env_file: Path, runner: Runner, process_env: Mapping[str, str]
) -> list[Finding]:
    findings = [check_python(tuple(sys.version_info[:3]))]
    findings.append(check_node(runner, process_env))
    psql_finding, psql = check_psql(runner, process_env)
    findings.append(psql_finding)

    env_findings, values = check_env(env_file, process_env, required_keys(root))
    findings += env_findings

    if psql is not None and values.get("DATABASE_URL"):
        findings += check_database(psql, values["DATABASE_URL"], runner, process_env)
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check this machine for development.")
    parser.add_argument("--env-file", type=Path, default=REPO_ROOT / ".env")
    args = parser.parse_args(argv)

    findings = run_checks(REPO_ROOT, args.env_file, run_command, os.environ)
    for finding in findings:
        print(f"{finding.level:<5} {finding.text}")
    failed = sum(1 for finding in findings if finding.level == FAIL)
    if failed:
        print(f"\n{failed} check(s) failed.")
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
