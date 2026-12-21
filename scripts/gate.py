"""Check the Wave 0 entry requirements for Wave 1."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
IDENTIFIER_TYPES = {"phone", "email", "social", "website"}
COPY_KEYS = {
    "UNKNOWN", "PENDING_REVIEW", "HIGH_RISK", "UNDER_APPEAL", "caution", "report_success",
    "rate_limit", "auth_failure", "generic_error", "cold_start", "demo_notice",
}


def shared_files_valid() -> bool:
    shared = ROOT / "shared"
    try:
        copy = json.loads((shared / "public-copy.json").read_text(encoding="utf-8"))
        cases = json.loads((shared / "normalization-cases.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(copy, dict) or set(copy) != COPY_KEYS:
        return False
    if not all(isinstance(line, str) and line.strip() for line in copy.values()):
        return False
    counts = dict.fromkeys(IDENTIFIER_TYPES, 0)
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
        if "expected" in case and not case["expected"]:
            return False
        inputs.add((identifier, raw))
        counts[identifier] += 1
    return min(counts.values()) >= 12 and (shared / "synthetic.md").is_file()


def run(label: str, script: str, *args: str) -> bool:
    if not (ROOT / script).is_file():
        sys.stdout.write(f"BLOCKED: {label}; missing {script}\n")
        return False
    result = subprocess.run([sys.executable, script, *args], cwd=ROOT, check=False)
    sys.stdout.write(f"{'PASS' if result.returncode == 0 else 'FAIL'}: {label}\n")
    return result.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wave", type=int, choices=[0])
    parser.add_argument("--scratch-db", help="isolated local database matching TEST_DATABASE_URL")
    options = parser.parse_args(argv)

    shared = shared_files_valid()
    sys.stdout.write(f"{'PASS' if shared else 'FAIL'}: shared fixture structure\n")
    doctor = run("environment doctor", "scripts/doctor.py")
    sandbox_args = ("--scratch-db", options.scratch_db) if options.scratch_db else ()
    checks = run("full local checks", "scripts/check", *sandbox_args)
    return 0 if all((shared, doctor, checks)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
