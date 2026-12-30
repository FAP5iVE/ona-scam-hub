"""Report task readiness using local main and local task branches."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GROUND = {f"ARC-{number:02}" for number in range(1, 11)}
FOUNDATIONS = {
    f"{lane}-{number:02}"
    for lane, count in (("DB", 5), ("BP", 3), ("BC", 1), ("FP", 7))
    for number in range(1, count + 1)
}
WAVE_TWO = {
    f"{lane}-{number:02}"
    for lane, first, last in (
        ("DB", 6, 19), ("BP", 4, 6), ("BC", 2, 4), ("BA", 1, 3),
        ("FP", 8, 8), ("FC", 1, 1), ("FA", 1, 1), ("ARC", 11, 11),
    )
    for number in range(first, last + 1)
}
WAVE_THREE = {
    f"{lane}-{number:02}"
    for lane, first, last in (
        ("BC", 5, 9), ("BA", 4, 5), ("FC", 2, 4), ("FA", 2, 2),
        ("FP", 9, 9), ("QA", 1, 2),
    )
    for number in range(first, last + 1)
}
WAVE = re.compile(r"^## Wave ([0-8])\b")
ROW = re.compile(r"^\| ([A-Z]+-\d{2}) \| ([^|]+) \|")
NEED = re.compile(r"\b(?:[A-Z]+-\d{2}|G[0-8]|[IS]-\d+)\b")
RANGE = re.compile(r"\b([A-Z]+)-(\d{2})\s*\.\.\s*\1-(\d{2})\b")
CLAIM = re.compile(r"^(?:feat|fix|docs|chore|agents)/([a-z]+-\d{2})(?:[-/]|$)")


@dataclass(frozen=True)
class Task:
    name: str
    wave: int
    needs: frozenset[str]
    owner_decision: bool


def parse_cards(markdown: str) -> list[Task]:
    wave = None
    tasks = []
    for line in markdown.splitlines():
        if match := WAVE.match(line):
            wave = int(match[1])
        elif line.startswith("## "):
            wave = None
        elif wave is not None and (row := ROW.match(line)):
            names = set(NEED.findall(row[2]))
            for lane, first, last in RANGE.findall(row[2]):
                names.update(f"{lane}-{number:02d}" for number in range(int(first), int(last) + 1))
            tasks.append(Task(row[1], wave, frozenset(names), "owner opens" in row[2].lower()))
    return tasks


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True, encoding="utf-8")


def completed_on_main(root: Path) -> set[str]:
    history = git(root, "log", "--reverse", "--topo-order", "--format=%(trailers:key=Task,key=Gate)", "main")
    completed = set()
    for line in history.splitlines():
        key, _, value = line.partition(":")
        name = value.strip()
        if key.lower() == "task" and re.fullmatch(r"[A-Z]+-\d{2}", name):
            completed.add(name)
        elif key.lower() == "gate" and re.fullmatch(r"G[0-8]", name):
            # A premature gate must not activate when a missing card lands later.
            prerequisites = {
                "G0": GROUND,
                "G1": FOUNDATIONS | {"G0"},
                "G2": WAVE_TWO | {"G1"},
                "G3": WAVE_THREE | {"G2"},
            }
            if prerequisites.get(name, set()) <= completed:
                completed.add(name)
    return completed


def classify(task: Task, completed: set[str], claimed: set[str], confirmed: set[str]) -> tuple[str, str]:
    if task.name in completed:
        return "done", ""
    needed = set(task.needs) - completed - {name for name in confirmed if re.fullmatch(r"[IS]-\d+", name)}
    if task.wave and f"G{task.wave - 1}" not in completed:
        needed.add(f"G{task.wave - 1}")
    if task.owner_decision and task.name not in confirmed:
        needed.add("owner approval")
    if needed:
        return "blocked", ", ".join(sorted(needed))
    if task.name in claimed:
        return "claimed", "local branch"
    return "ready", ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ready", action="store_true", help="hide claimed or blocked tasks")
    parser.add_argument("--lane", help="filter to a lane, such as ARC")
    parser.add_argument("--wave", type=int, choices=range(9))
    parser.add_argument("--confirm", action="append", default=[], help="known owner input, such as I-1")
    args = parser.parse_args(argv)
    try:
        plan = (ROOT / "docs/plan/03-IMPLEMENTATION-PLAN.md").read_text(encoding="utf-8")
        completed = completed_on_main(ROOT)
        branches = git(ROOT, "for-each-ref", "--format=%(refname:short)", "refs/heads/")
    except (OSError, subprocess.CalledProcessError):
        sys.stderr.write("Could not read the task cards or local main history.\n")
        return 1
    claimed = {match[1].upper() for branch in branches.splitlines() if (match := CLAIM.match(branch))}
    for task in parse_cards(plan):
        if args.lane and not task.name.startswith(args.lane.upper() + "-"):
            continue
        if args.wave is not None and task.wave != args.wave:
            continue
        state, detail = classify(task, completed, claimed, set(args.confirm))
        if not args.ready or state == "ready":
            sys.stdout.write(f"{task.name}  wave {task.wave}  {state}{': ' + detail if detail else ''}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
