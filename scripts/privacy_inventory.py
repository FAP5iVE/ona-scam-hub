"""Compare the privacy inventory to the migrated catalog rows on stdin."""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

CHECKLIST = Path(__file__).resolve().parents[1] / "docs/PRIVACY-CHECKLIST.md"
NAME = r"[a-z][a-z0-9_]*"
TABLE_ROW = re.compile(rf"^\| `({NAME})` \| ((?:`{NAME}`(?:, )?)+) \|")
COLUMN = re.compile(rf"`({NAME})`")
CATALOG_ROW = re.compile(rf"({NAME})\|({NAME})")


def main() -> int:
    documented = Counter(
        (row[1], column)
        for line in CHECKLIST.read_text(encoding="utf-8").splitlines()
        if (row := TABLE_ROW.match(line))
        for column in COLUMN.findall(row[2])
    )
    observed: Counter[tuple[str, str]] = Counter()
    for line in sys.stdin:
        if not (row := CATALOG_ROW.fullmatch(line.rstrip("\r\n"))):
            sys.stderr.write("Expected one table|column catalog pair per line.\n")
            return 1
        observed[(row[1], row[2])] += 1

    if not observed:
        sys.stderr.write("No migrated tables were visible in the catalog.\n")
        return 1
    for label, mismatches in (
        ("Missing from inventory", observed - documented),
        ("Unexpected or repeated in inventory", documented - observed),
    ):
        for table, column in sorted(mismatches):
            sys.stderr.write(f"{label}: {table}.{column}\n")

    if observed != documented or any(count != 1 for count in observed.values()):
        return 1
    tables = {table for table, _ in observed}
    sys.stdout.write(
        f"PASS: {len(tables)} tables and {len(observed)} columns documented.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
