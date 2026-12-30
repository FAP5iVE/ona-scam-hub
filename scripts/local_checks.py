"""Run applicable repository checks locally without installing tools."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

if __package__:
    from .doctor import read_env_file
else:
    from doctor import read_env_file

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("secrets", "guards", "database", "backend", "frontend")
MISSING = 2
FAILED = 1
SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----"),
    re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b"),
    re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    re.compile(rb"^\s*(?:export\s+)?(?:DATABASE_URL|TEST_DATABASE_URL|JWT_SECRET|PROXY_SHARED_SECRET|"
               rb"IDENTIFIER_HMAC_KEY|REMOTE_DATABASE_URL|[A-Z0-9_]*_PASSWORD)"
               rb"""\s*=\s*(?!\s*["']{2}\s*(?:#|$))[^\s#].*$"""),
)


def report(status: str, label: str) -> None:
    sys.stdout.write(f"{status}: {label}\n")


def run_check(label: str, command: list[str], cwd: Path, env: dict[str, str]) -> int:
    """Print verdicts rather than child output, which may contain input or credentials."""
    try:
        process = subprocess.run(
            command, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        report("BLOCKED", f"{label}: could not start the command")
        return MISSING
    if process.returncode:
        report("FAIL", f"{label} (exit {process.returncode})")
        return FAILED
    report("PASS", label)
    return 0


def scan_git(root: Path, env: dict[str, str], *args: str) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=root, env=env, capture_output=True, check=True
    ).stdout


def secret_lines(contents: bytes) -> set[int]:
    return {number for number, line in enumerate(contents.splitlines(), 1)
            if any(pattern.search(line) for pattern in SECRET_PATTERNS)}


def secret_scan(root: Path, env: dict[str, str]) -> int:
    findings: set[tuple[str, int]] = set()
    credential_files: set[str] = set()
    try:
        visible = scan_git(root, env, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        staged = scan_git(root, env, "diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z", "--")
        staged_paths = set(staged.decode("utf-8").split("\0")) - {""}
        paths = set(visible.decode("utf-8").split("\0")) - {""}
        for name in paths | staged_paths:
            path = root / name
            filename = path.name.lower()
            if filename in {".env", "env.zip"} or (
                filename.startswith(".env.") and filename != ".env.example"
            ):
                credential_files.add(name)
                continue
            lines = set()
            if not name.startswith("archive/"):
                if path.is_symlink():
                    lines.update(secret_lines(os.fsencode(os.readlink(path))))
                elif path.is_file():
                    lines.update(secret_lines(path.read_bytes()))
            if name in staged_paths:
                lines.update(secret_lines(scan_git(root, env, "show", f":{name}")))
            findings.update((name, line) for line in lines)
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        report("BLOCKED", "secret scan could not read candidate files")
        return MISSING
    for name in sorted(credential_files):
        report("FAIL", f"credential file must stay out of Git: {name}")
    for name, line in sorted(findings):
        report("FAIL", f"possible secret at {name}:{line}")
    if findings or credential_files:
        return FAILED
    report("PASS", "secret scan")
    return 0


def no_database_env(env: dict[str, str]) -> dict[str, str]:
    return {
        name: value for name, value in env.items()
        if not name.upper().startswith("PG") and name.upper() not in {
            "DATABASE_URL", "TEST_DATABASE_URL", "REMOTE_DATABASE_URL", "DB_NAME"
        }
    }


def scratch_environment(env: dict[str, str], database: str | None) -> dict[str, str] | None:
    """Use only an explicitly designated, matching local test database."""
    url = env.get("TEST_DATABASE_URL", "")
    if not database or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,62}", database):
        return None
    if database.lower() in {"postgres", "template0", "template1", "ona_dev"}:
        return None
    try:
        development = urlsplit(env.get("DATABASE_URL", ""))
        if database in {unquote(development.path.removeprefix("/")), env.get("DB_NAME")}:
            return None
        target = urlsplit(url)
        target.port  # Validate explicit port syntax without connecting.
    except ValueError:
        return None
    if (
        target.scheme not in {"postgresql", "postgres"}
        or target.hostname not in {"127.0.0.1", "::1", "localhost"}
        or target.query or target.fragment
        or target.path != f"/{database}"
    ):
        return None
    return no_database_env(env) | {
        "DATABASE_URL": url, "TEST_DATABASE_URL": url, "REMOTE_DATABASE_URL": "", "DB_NAME": "",
        "ENV": "test",
    }


def guard_checks(root: Path, env: dict[str, str]) -> int:
    if not (root / "scripts/guards.py").is_file():
        report("BLOCKED", "guards: ARC-05 script is missing")
        return MISSING
    status = run_check("repository guards", [sys.executable, "scripts/guards.py"], root, env)
    if not any((root / "scripts/guards_tests").glob("test*.py")):
        report("BLOCKED", "guards: regression fixtures are missing")
        return MISSING
    fixtures = [sys.executable, "-m", "unittest", "discover", "-s", "scripts/guards_tests"]
    guards = run_check("guard fixtures", fixtures, root, env)
    if not any((root / "scripts/tests").glob("test*.py")):
        report("BLOCKED", "tooling tests are missing")
        return MISSING
    tests = [sys.executable, "-m", "unittest", "discover", "-s", "scripts/tests"]
    return max(status, guards, run_check("tooling tests", tests, root, env))


def database_checks(
    root: Path, env: dict[str, str], scratch: str | None, *, explicit: bool
) -> int:
    if not (root / "scripts/dbtool.py").is_file():
        report("BLOCKED", "database: ARC-04 tool is missing")
        return MISSING
    has_migrations = any((root / "db/migrations").glob("*.sql"))
    has_seed = (root / "db/seed/dev_seed.sql").is_file()
    has_tests = any((root / "db/tests").glob("*.sql"))
    if not explicit and not (scratch or has_migrations or has_seed or has_tests):
        report("SKIP", "database: no SQL scaffold yet; select --group database to verify a scratch rebuild")
        return 0
    child_env = scratch_environment(env, scratch)
    if child_env is None:
        report("BLOCKED", "database: set a local TEST_DATABASE_URL and pass its isolated name to --scratch-db")
        return MISSING
    if not shutil.which("psql"):
        report("BLOCKED", "database: psql is missing")
        return MISSING
    for step, applicable in (("rebuild", True), ("seed", has_seed), ("test", has_tests)):
        if not applicable:
            report("SKIP", f"database {step}: no SQL files")
            continue
        status = run_check(f"database {step}", [sys.executable, "scripts/dbtool.py", step], root, child_env)
        if status:
            return status
    return 0


def backend_coverage(path: Path) -> int:
    try:
        coverage = json.loads(path.read_text(encoding="utf-8"))
        summaries = {"backend": coverage["totals"]}
        for raw_name, measured in coverage["files"].items():
            name = Path(raw_name).as_posix()
            if name.startswith(("app/domain/", "app/security/", "app/services/")) or name in {
                "app/api/deps.py", "app/api/error_handlers.py", "app/logging_config.py",
                "app/middleware/request_id.py",
            }:
                summaries[name] = measured["summary"]
        failed = False
        for name, summary in summaries.items():
            statements, branches = (80, 70) if name == "backend" else (90, 85)
            for label, executed, total, floor in (
                ("statement", "covered_lines", "num_statements", statements),
                ("branch", "covered_branches", "num_branches", branches),
            ):
                if summary[executed] * 100 < summary[total] * floor:
                    report("FAIL", f"{name} {label} coverage: {summary[executed]}/{summary[total]} below {floor}%")
                    failed = True
    except (OSError, ValueError, KeyError, TypeError):
        report("BLOCKED", "backend coverage report is missing or invalid")
        return MISSING
    if failed:
        return FAILED
    report("PASS", "backend statement and branch coverage floors")
    return 0


def backend_checks(root: Path, env: dict[str, str], scratch: str | None, *, explicit: bool) -> int:
    backend = root / "backend"
    if not (backend / "pyproject.toml").is_file():
        if not explicit and not any((backend / "app").rglob("*.py")):
            report("SKIP", "backend: no Python scaffold yet")
            return 0
        report("BLOCKED", "backend: pyproject.toml is missing")
        return MISSING
    if sys.version_info[:2] != (3, 12):
        report("BLOCKED", "backend: use Python 3.12")
        return MISSING
    child_env = no_database_env(env) | {
        "DATABASE_URL": "", "TEST_DATABASE_URL": "", "REMOTE_DATABASE_URL": "", "DB_NAME": "",
        "ENV": "test",
    }
    checks = (
        ("backend lint", ["ruff", "check", "."]),
        ("backend format", ["ruff", "format", "--check", "."]),
        ("backend types", ["mypy", "app"]),
    )
    status = max(run_check(label, [sys.executable, "-m", *args], backend, child_env)
                 for label, args in checks)
    if any((root / "db/migrations").glob("*.sql")):
        child_env = scratch_environment(env, scratch)
        if child_env is None:
            report("BLOCKED", "backend tests: use the isolated --scratch-db with TEST_DATABASE_URL")
            return MISSING
    with TemporaryDirectory(prefix="ona-coverage-") as scratch_report:
        coverage_file = Path(scratch_report) / "backend.json"
        coverage = [sys.executable, "-m", "pytest", "--cov", f"--cov-report=json:{coverage_file}"]
        tests = run_check("backend tests and coverage", coverage, backend, child_env)
        return max(status, tests) if status or tests else backend_coverage(coverage_file)


def frontend_checks(root: Path, env: dict[str, str], *, explicit: bool) -> int:
    frontend = root / "frontend"
    if not (frontend / "package.json").is_file():
        if not explicit and not any(path.is_file() and path.name != ".gitkeep" for path in
                                    (frontend / "src").rglob("*")):
            report("SKIP", "frontend: no Node scaffold yet")
            return 0
        report("BLOCKED", "frontend: package.json is missing")
        return MISSING
    node, npm = shutil.which("node"), shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not node or not npm:
        report("BLOCKED", "frontend: install the pinned Node 24 environment")
        return MISSING
    try:
        version = subprocess.check_output([node, "--version"], cwd=frontend, env=env, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        version = b""
    if not version.strip().startswith(b"v24."):
        report("BLOCKED", "frontend: use Node 24")
        return MISSING
    if not (frontend / "node_modules").is_dir():
        report("BLOCKED", "frontend: install packages from the checked-in lockfile first")
        return MISSING
    checks = (
        ("frontend types", ["run", "typecheck"]),
        ("frontend lint", ["run", "lint"]),
        ("frontend format", ["exec", "--offline", "--", "prettier", "--check", "."]),
        ("frontend unit tests", ["exec", "--offline", "--", "vitest", "run"]),
        ("frontend build", ["run", "build"]),
        ("frontend browser tests", ["exec", "--offline", "--", "playwright", "test"]),
    )
    return max(run_check(label, [npm, *args], frontend, env) for label, args in checks)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=GROUPS, action="append", help="run only the named check group")
    parser.add_argument("--scratch-db", help="isolated local database matching TEST_DATABASE_URL; rebuild drops it")
    args = parser.parse_args(argv)
    env = dict(os.environ)
    if args.scratch_db:
        path = ROOT / ".env"
        if path.is_file():
            try:
                local = read_env_file(path)
            except (OSError, UnicodeError):
                report("BLOCKED", "cannot read .env")
                return MISSING
            for key in ("DATABASE_URL", "TEST_DATABASE_URL", "DB_NAME"):
                if key in local:
                    env.setdefault(key, local[key])
        env["IDENTIFIER_HMAC_KEY"] = secrets.token_hex(32)
    clean_env = no_database_env(env)
    selected = args.group or GROUPS
    explicit = args.group is not None
    checks = {
        "secrets": lambda: secret_scan(ROOT, clean_env),
        "guards": lambda: guard_checks(ROOT, clean_env),
        "database": lambda: database_checks(ROOT, env, args.scratch_db, explicit=explicit),
        "backend": lambda: backend_checks(ROOT, env, args.scratch_db, explicit=explicit),
        "frontend": lambda: frontend_checks(ROOT, clean_env, explicit=explicit),
    }
    return max(checks[group]() for group in GROUPS if group in selected)


if __name__ == "__main__":
    raise SystemExit(main())
