"""Run the Wave 5 browser journeys twice on a fresh local synthetic database."""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, build_opener

from dbtool import (
    DbtoolError,
    Psql,
    apply_migration,
    apply_seed,
    from_url,
    load_migrations,
    load_values,
)
from local_checks import ROOT, no_database_env, scratch_environment


class JourneyError(Exception):
    pass


def test_environment(database: str) -> dict[str, str]:
    values = {
        key: value
        for key, value in load_values(ROOT / ".env").items()
        if key in {"DATABASE_URL", "TEST_DATABASE_URL", "DB_NAME"}
    }
    scratch = scratch_environment(values | dict(os.environ), database)
    if scratch is None:
        raise JourneyError(
            "TEST_DATABASE_URL must name the matching disposable local database."
        )
    return scratch | {
        "IDENTIFIER_HMAC_KEY": secrets.token_urlsafe(48),
        "JWT_SECRET": secrets.token_urlsafe(48),
        "PROXY_SHARED_SECRET": secrets.token_urlsafe(48),
        "OTP_SENDER": "console",
        "CORS_ORIGINS": "[]",
        "LOG_LEVEL": "INFO",
        "ACCESS_TOKEN_TTL_MINUTES": "15",
        "REFRESH_TOKEN_TTL_DAYS": "14",
        "DB_POOL_MAX": "5",
    }


@contextmanager
def seeded_database(environment: dict[str, str]) -> Iterator[None]:
    database = Psql(from_url(environment["DATABASE_URL"]), environment)
    migrations = load_migrations(ROOT)
    database.check_version("postgres")
    arguments = ["-v", "db_name=" + database.database]
    database.run(
        "postgres",
        arguments,
        "Create disposable database (name must be unused)",
        stdin='CREATE DATABASE :"db_name";\n',
    )
    try:
        for migration in migrations:
            apply_migration(database, migration)
        apply_seed(database, ROOT / "db/seed/dev_seed.sql", environment)
        yield
    finally:
        database.run(
            "postgres",
            arguments,
            "Drop disposable database",
            stdin='DROP DATABASE :"db_name";\n',
        )


def available_port(port: int = 0) -> int:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            raise JourneyError(
                "The requested local frontend port is unavailable."
            ) from None
        return probe.getsockname()[1]


def wait_for_backend(process: subprocess.Popen[bytes], origin: str) -> None:
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise JourneyError(
                f"FastAPI exited before readiness (exit {process.returncode})."
            )
        try:
            with opener.open(origin + "/api/v1/ready", timeout=2) as response:
                if response.status == 200 and json.load(response) == {
                    "status": "ready"
                }:
                    return
        except (OSError, ValueError):
            time.sleep(0.25)
    raise JourneyError("FastAPI did not report readiness within 40 seconds.")


@contextmanager
def real_backend(
    environment: dict[str, str], console: Path, port: int
) -> Iterator[None]:
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:create_app",
        "--factory",
        "--no-proxy-headers",
        "--no-access-log",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    with (
        console.open("wb") as stderr,
        subprocess.Popen(
            command,
            cwd=ROOT / "backend",
            env=environment,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
        ) as process,
    ):
        try:
            wait_for_backend(process, f"http://127.0.0.1:{port}")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def report_journeys(scratch: Path, proxy_secret: str) -> None:
    browser_output = scratch / "playwright.log"
    if not browser_output.is_file():
        return
    traces = browser_output.read_text(encoding="utf-8", errors="replace")
    otp_codes = re.findall(
        r'"event":\s*"synthetic_registration_otp",\s*"code":\s*"([0-9]{6})"',
        (scratch / "otp-console.log").read_text(encoding="utf-8", errors="replace"),
    )
    for private_value in (*otp_codes, proxy_secret, str(scratch)):
        traces = traces.replace(private_value, "[redacted]")
    traces = re.sub(r"(?:\+|%2[bB]|00)?265(?:[\s.-]*[0-9]){9}\b", "[redacted]", traces)
    # The verbose action log can echo test form values, including passphrases.
    traces = "\n".join(
        line
        for line in traces.splitlines()
        if not re.search(r"\b(?:fill|type)\(", line)
    )
    traces += "\n"
    sys.stdout.write(traces)


def real_journeys(
    npm: str,
    environment: dict[str, str],
    frontend_port: int,
    selection: tuple[str, ...],
) -> None:
    backend_port = available_port()
    while backend_port == frontend_port:
        backend_port = available_port()
    with TemporaryDirectory(prefix="ona-qa03-") as directory:
        scratch = Path(directory)
        console = scratch / "otp-console.log"
        browser_output = scratch / "playwright.log"
        frontend_env = no_database_env(environment)
        del frontend_env["IDENTIFIER_HMAC_KEY"], frontend_env["JWT_SECRET"]
        frontend_env.update(
            APP_ENV="test",
            ONA_E2E_TARGET="real",
            ONA_E2E_PORT=str(frontend_port),
            ONA_E2E_OTP_LOG=str(console),
            API_BASE_URL=f"http://127.0.0.1:{backend_port}",
        )
        command = [
            npm,
            "exec",
            "--offline",
            "--",
            "playwright",
            "test",
            "--reporter",
            "list",
            "--output",
            str(scratch / "artifacts"),
            *selection,
        ]
        try:
            with (
                seeded_database(environment),
                real_backend(environment, console, backend_port),
                browser_output.open("wb") as output,
            ):
                completed = subprocess.run(
                    command,
                    cwd=ROOT / "frontend",
                    env=frontend_env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
        finally:
            report_journeys(scratch, environment["PROXY_SHARED_SECRET"])
        if completed.returncode:
            raise JourneyError(
                f"Real-stack browser journeys failed (exit {completed.returncode})."
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scratch-db",
        required=True,
        help="unused name matching local TEST_DATABASE_URL",
    )
    parser.add_argument(
        "--port", type=int, default=0, help="optional local Next.js port"
    )
    options = parser.parse_args()
    if not 0 <= options.port <= 65_535:
        parser.error("--port must be between 0 and 65535")
    try:
        environment = test_environment(options.scratch_db)
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if npm is None or not (ROOT / "frontend/.next/BUILD_ID").is_file():
            raise JourneyError(
                "Install the pinned frontend dependencies and run npm run build first."
            )
        frontend_port = available_port(options.port)
        for index in (1, 2):
            sys.stdout.write(f"QA-03 real-stack run {index}/2\n")
            for label, selection in (
                (
                    "lookup, account, reports and feed",
                    ("--grep-invert", r"@axe-(public|member|staff)\b|review\.spec\.ts"),
                ),
                ("appeal, merchant and moderation", ("--grep", r"review\.spec\.ts")),
                ("axe public routes", ("--grep", r"@axe-public\b")),
                ("axe reporter and merchant routes", ("--grep", r"@axe-member\b")),
                ("axe moderator and admin routes", ("--grep", r"@axe-staff\b")),
            ):
                sys.stdout.write(f"QA-03 real-stack {label}\n")
                sys.stdout.flush()
                real_journeys(npm, environment, frontend_port, selection)
    except (DbtoolError, JourneyError) as error:
        sys.stderr.write(f"QA-03: {error}\n")
        return 1
    except (OSError, KeyboardInterrupt):
        sys.stderr.write("QA-03: local tooling stopped before both runs completed.\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
