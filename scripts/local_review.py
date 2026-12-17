"""Read-only identification and verification of a committed local candidate."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReviewError(Exception):
    pass


def git(root: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, encoding="utf-8", check=False
    )
    if completed.returncode:
        raise ReviewError(f"Cannot inspect the candidate with git {args[0]}.")
    return completed.stdout


def candidate(root: Path, base: str) -> dict[str, str | list[str]]:
    """Return the immutable base and commit, plus the review handoff's path list."""
    if git(root, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ReviewError("Commit the candidate before requesting approval; the worktree is not clean.")
    base_sha = git(root, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}").strip()
    commit_sha = git(root, "rev-parse", "--verify", "HEAD^{commit}").strip()
    if base_sha != git(root, "merge-base", base_sha, commit_sha).strip():
        raise ReviewError("The approved base must be an ancestor of the candidate commit.")
    paths = git(root, "diff", "--name-only", "--no-renames", "-z", base_sha, commit_sha, "--")
    if not paths:
        raise ReviewError("The candidate has no changed paths.")
    return {"base": base_sha, "candidate": commit_sha, "paths": sorted(paths.rstrip("\0").split("\0"))}


def verify_review(
    root: Path, base: str, record: Path, task: str, author: str, reviewer: str
) -> None:
    """Match the coordinator's trusted handoff; this does not authenticate its author."""
    author, reviewer = author.strip().casefold(), reviewer.strip().casefold()
    if not author or not reviewer or author == reviewer:
        raise ReviewError("Assign a reviewer who did not author the candidate.")
    try:
        handoff = json.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ReviewError("Missing or invalid local review record.") from None
    if not isinstance(handoff, dict):
        raise ReviewError("Invalid local review record.")
    verdict = {"task": task, "author": author, "reviewer": reviewer, "verdict": "approved"}
    for field, expected in verdict.items():
        value = handoff.get(field)
        if not isinstance(value, str) or value.strip().casefold() != expected.casefold():
            raise ReviewError(f"Review record does not match the assigned {field}.")
    for field, expected in candidate(root, base).items():
        if handoff.get(field) != expected:
            raise ReviewError(f"Approval does not match the reviewed {field}.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="approved base revision")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("candidate", help="print candidate fields to include in the local handoff")
    verify = commands.add_parser("verify", help="verify the coordinator's independent approval")
    verify.add_argument("--record", required=True, type=Path)
    verify.add_argument("--task", required=True)
    verify.add_argument("--author", required=True)
    verify.add_argument("--reviewer", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "candidate":
            sys.stdout.write(json.dumps(candidate(ROOT, args.base), indent=2) + "\n")
        else:
            verify_review(ROOT, args.base, args.record, args.task, args.author, args.reviewer)
            sys.stdout.write("PASS: independent local review matches the exact candidate.\n")
    except (OSError, ReviewError) as error:
        message = str(error) if isinstance(error, ReviewError) else "Cannot read the candidate."
        sys.stderr.write(f"BLOCKED: {message}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
