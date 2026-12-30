"""Verify the implemented gates against a disposable local database."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from .local_checks import scratch_environment
    from .status import FOUNDATIONS, GROUND, WAVE_TWO, completed_on_main, git
else:
    from local_checks import scratch_environment
    from status import FOUNDATIONS, GROUND, WAVE_TWO, completed_on_main, git

ROOT = Path(__file__).resolve().parents[1]
IDENTIFIER_TYPES = {"phone", "email", "social", "website"}
# This component preview returns 404 in both deployed modes.
DEV_PREVIEW = "src/app/%5Fkit/**"


def synthetic_value(identifier: str, canonical: str) -> bool:
    if identifier == "phone":
        return re.fullmatch(r"\+265000000[0-9]{3}", canonical) is not None
    if identifier == "email":
        local, separator, host = canonical.partition("@")
        if not local or not separator or "@" in host:
            return False
    elif identifier == "website":
        host = canonical
    else:
        return bool(canonical.strip())
    return re.fullmatch(r"(?:[a-z0-9-]+\.)*example\.test", host) is not None


def shared_files_valid() -> bool:
    shared = ROOT / "shared"
    try:
        spec = (ROOT / "docs/spec/09-FRONTEND-SPEC.md").read_text(encoding="utf-8")
        wording = spec.partition("## 9. Pinned wording")[2].split("\n## ", 1)[0]
        pinned = dict(re.findall(r"^\| `(\w+)` \| (.+) \|$", wording, re.MULTILINE))
        copy = json.loads((shared / "public-copy.json").read_text(encoding="utf-8"))
        cases = json.loads((shared / "normalization-cases.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not pinned or copy != pinned:
        return False
    counts = dict.fromkeys(IDENTIFIER_TYPES, 0)
    accepted = set()
    rejected = set()
    inputs: set[tuple[str, str]] = set()
    if not isinstance(cases, list):
        return False
    for case in cases:
        if not isinstance(case, dict) or set(case) not in ({"type", "input", "expected"}, {"type", "input", "error"}):
            return False
        if not all(isinstance(value, str) for value in case.values()):
            return False
        identifier, raw = case["type"], case["input"]
        if identifier not in counts or (identifier, raw) in inputs:
            return False
        if "error" in case and case["error"] != f"invalid_{identifier}":
            return False
        if "expected" in case:
            if not synthetic_value(identifier, case["expected"]):
                return False
            accepted.add(identifier)
        else:
            rejected.add(identifier)
        inputs.add((identifier, raw))
        counts[identifier] += 1
    return (
        min(counts.values()) >= 12
        and accepted == rejected == IDENTIFIER_TYPES
        and (shared / "synthetic.md").is_file()
    )


def acceptance_ready(root: Path, wave: int = 0) -> bool:
    try:
        if git(root, "branch", "--show-current").strip() != "main" or git(root, "status", "--porcelain"):
            sys.stderr.write("BLOCKED: formal acceptance requires a clean local main.\n")
            return False
        required = {0: GROUND, 1: FOUNDATIONS | {"G0"}, 2: WAVE_TWO | {"G1"}}[wave]
        missing = required - completed_on_main(root)
    except (OSError, subprocess.CalledProcessError):
        sys.stderr.write("BLOCKED: cannot verify local main.\n")
        return False
    if missing:
        sys.stderr.write(f"BLOCKED: missing reviewed tasks {', '.join(sorted(missing))}\n")
        return False
    return True


def run(label: str, script: str, *args: str) -> bool:
    if not (ROOT / script).is_file():
        sys.stdout.write(f"BLOCKED: {label}; missing {script}\n")
        return False
    check = subprocess.run([sys.executable, script, *args], cwd=ROOT, check=False)
    sys.stdout.write(f"{'PASS' if check.returncode == 0 else 'FAIL'}: {label}\n")
    return check.returncode == 0


def foundations(scratch: str) -> bool:
    if not acceptance_ready(ROOT, 1):
        return False
    required = (
        "db/migrations/001_extensions_and_helpers.sql",
        "db/migrations/002_settings_reference.sql",
        "db/migrations/003_users.sql",
        "db/migrations/004_identifiers_claims.sql",
        "db/tests/constraints_fail.sql",
        "backend/pyproject.toml",
        "backend/tests/unit/test_normalization.py",
        "frontend/package.json",
        "frontend/src/lib/schemas/identifier.ts",
        "frontend/src/app/api/proxy/[...path]/route.ts",
    )
    for path in required:
        if not (ROOT / path).is_file():
            sys.stderr.write(f"BLOCKED: missing foundation file {path}\n")
            return False
    if not shared_files_valid():
        sys.stderr.write("FAIL: shared fixture structure\n")
        return False
    # The full run includes another clean rebuild, backend and frontend suites.
    args = ("--scratch-db", scratch)
    if not run("first rebuild and SQL assertions", "scripts/local_checks.py", "--group", "database", *args):
        return False
    if not run("second rebuild and full local checks", "scripts/check", *args):
        return False
    return acceptance_ready(ROOT, 1)


def frontend_coverage(report: Path, frontend: Path) -> bool:
    try:
        summary = json.loads(report.read_text(encoding="utf-8"))
        source = frontend / "src"
        modules = {
            file.relative_to(frontend).as_posix()
            for file in source.rglob("*")
            if file.suffix in {".ts", ".tsx"} and not file.name.endswith(".d.ts")
            and not file.is_relative_to(source / "app/%5Fkit")
        }
        files = {
            Path(name).resolve().relative_to(frontend).as_posix(): metrics
            for name, metrics in summary.items() if name != "total"
        }
        if not modules or modules != files.keys():
            sys.stderr.write("FAIL: coverage report does not match the authored frontend files.\n")
            return False
        critical = {
            name for name in modules
            if name.startswith(("src/app/api/auth/", "src/app/api/proxy/", "src/lib/auth/"))
            or name == "src/lib/api/server.ts"
        }
        passed = True
        for name, metrics in [("frontend", summary["total"]), *sorted(files.items())]:
            if name != "frontend" and name not in critical:
                continue
            for kind, floor in zip(("statements", "branches"), (90, 85) if name in critical else (80, 70)):
                total, covered = metrics[kind]["total"], metrics[kind]["covered"]
                meets_floor = 0 <= covered <= total and covered * 100 >= total * floor
                sys.stdout.write(f"{'PASS' if meets_floor else 'FAIL'}: {name} {kind} {covered}/{total} (floor {floor}%)\n")
                passed &= meets_floor
        return passed
    except (OSError, KeyError, TypeError, ValueError):
        sys.stderr.write("BLOCKED: frontend coverage report is missing or invalid.\n")
        return False


def schema_gate(scratch: str) -> bool:
    for evidence in ("docs/perf/db-evidence.md", "docs/ui/calibration.md"):
        if not (ROOT / evidence).is_file():
            sys.stderr.write(f"BLOCKED: G2 evidence is missing: {evidence}.\n")
            return False
    env = scratch_environment(dict(os.environ), scratch)
    if env is None:
        sys.stderr.write("BLOCKED: set TEST_DATABASE_URL to the named disposable local database.\n")
        return False
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        sys.stderr.write("BLOCKED: frontend coverage requires npm and the matching Vitest V8 provider.\n")
        return False
    checks = (
        run("full local checks", "scripts/check", "--scratch-db", scratch),
        run("fresh seeded SQL checks", "scripts/local_checks.py", "--group", "database", "--scratch-db", scratch),
    )
    if not all(checks):
        return False
    race = subprocess.run(
        [sys.executable, "-m", "db.tests.race_claim", "--scratch-db", scratch],
        cwd=ROOT, env=env, check=False,
    )
    if race.returncode != 0:
        return False
    frontend = ROOT / "frontend"
    with TemporaryDirectory(prefix="ona-g2-coverage-") as reports:
        measured = subprocess.run(
            [npm, "exec", "--offline", "--", "vitest", "run", "--coverage",
             "--coverage.include=src/**/*.{ts,tsx}", "--coverage.exclude=src/**/*.d.ts",
             f"--coverage.exclude={DEV_PREVIEW}",
             "--coverage.reporter=json-summary", f"--coverage.reportsDirectory={reports}"],
            cwd=frontend, check=False,
        )
        return measured.returncode == 0 and frontend_coverage(Path(reports) / "coverage-summary.json", frontend)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wave", type=int, choices=[0, 1, 2])
    parser.add_argument("--scratch-db", required=True, help="disposable local TEST_DATABASE_URL database to rebuild")
    parser.add_argument(
        "--confirm-owner-checks", action="store_true",
        help="attest the selected gate's owner checks, then check reviewed tasks on clean main",
    )
    options = parser.parse_args(argv)
    if not options.scratch_db.strip():
        parser.error("--scratch-db must name a disposable local database")
    if options.wave == 2:
        if not schema_gate(options.scratch_db):
            return 1
        if not options.confirm_owner_checks:
            sys.stdout.write("G2 automated checks passed. Formal acceptance also requires the owner checks.\n")
            return 0
        if not acceptance_ready(ROOT, 2):
            return 1
        sys.stdout.write("G2 checks passed with owner confirmation. Record Gate: G2 on local main.\n")
        return 0
    if options.wave == 1:
        if options.confirm_owner_checks:
            parser.error("--confirm-owner-checks applies only to Waves 0 and 2")
        if not foundations(options.scratch_db):
            return 1
        sys.stdout.write("G1 automated checks passed. Review coverage before recording Gate: G1.\n")
        return 0

    shared = shared_files_valid()
    sys.stdout.write(f"{'PASS' if shared else 'FAIL'}: shared fixture structure\n")
    doctor = run("environment doctor", "scripts/doctor.py")
    checks = run("full local checks", "scripts/check", "--scratch-db", options.scratch_db)
    if not all((shared, doctor, checks)):
        return 1
    if not options.confirm_owner_checks:
        sys.stdout.write("Automated checks passed. Formal G0 acceptance is separate.\n")
        return 0
    if not acceptance_ready(ROOT):
        return 1
    sys.stdout.write("G0 checks passed with owner confirmation. Record Gate: G0 on local main.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
