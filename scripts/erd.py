"""Render the applied local PostgreSQL schema as a Mermaid ERD."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

if __package__:
    from .dbtool import ROOT, DbtoolError, Psql, select_target
else:
    from dbtool import ROOT, DbtoolError, Psql, select_target

CATALOG = """
WITH relations AS (
    SELECT relation.oid, relation.relname
    FROM pg_catalog.pg_class AS relation
    JOIN pg_catalog.pg_namespace AS schema ON schema.oid = relation.relnamespace
    WHERE schema.nspname = 'public' AND relation.relkind IN ('r', 'p')
),
columns AS (
    SELECT relation.relname, attribute.attnum, attribute.attname, column_type.typname,
        EXISTS (
            SELECT FROM pg_catalog.pg_constraint AS key
            WHERE key.conrelid = relation.oid AND key.contype = 'p'
                AND attribute.attnum = ANY(key.conkey)
        ) AS primary_key,
        EXISTS (
            SELECT FROM pg_catalog.pg_constraint AS key
            WHERE key.conrelid = relation.oid AND key.contype = 'f'
                AND attribute.attnum = ANY(key.conkey)
        ) AS foreign_key
    FROM relations AS relation
    JOIN pg_catalog.pg_attribute AS attribute ON attribute.attrelid = relation.oid
    JOIN pg_catalog.pg_type AS column_type ON column_type.oid = attribute.atttypid
    WHERE attribute.attnum > 0 AND NOT attribute.attisdropped
),
foreign_keys AS (
    SELECT child.relname AS child, parent.relname AS parent, key.conname AS name, key.confdeltype AS on_delete,
        EXISTS (
            SELECT FROM pg_catalog.pg_constraint AS unique_key
            WHERE unique_key.conrelid = child.oid AND unique_key.contype IN ('p', 'u')
                AND unique_key.conkey <@ key.conkey
        ) AS unique_child,
        bool_or(NOT child_column.attnotnull) AS optional_parent,
        string_agg(child_column.attname, ', ' ORDER BY pair.ordinal) AS child_columns,
        string_agg(parent_column.attname, ', ' ORDER BY pair.ordinal) AS parent_columns
    FROM pg_catalog.pg_constraint AS key
    JOIN relations AS child ON child.oid = key.conrelid
    JOIN relations AS parent ON parent.oid = key.confrelid
    CROSS JOIN LATERAL unnest(key.conkey, key.confkey) WITH ORDINALITY AS pair(child_column, parent_column, ordinal)
    JOIN pg_catalog.pg_attribute AS child_column
        ON child_column.attrelid = child.oid AND child_column.attnum = pair.child_column
    JOIN pg_catalog.pg_attribute AS parent_column
        ON parent_column.attrelid = parent.oid AND parent_column.attnum = pair.parent_column
    WHERE key.contype = 'f'
    GROUP BY child.oid, child.relname, parent.relname, key.oid, key.conname, key.confdeltype
)
SELECT json_build_object(
    'tables', (SELECT json_agg(relname ORDER BY relname) FROM relations),
    'columns', (SELECT json_agg(columns ORDER BY relname, attnum) FROM columns),
    'foreign_keys', (SELECT json_agg(foreign_keys ORDER BY child, name) FROM foreign_keys)
);
"""

_DELETE = {
    "a": "NO ACTION",
    "c": "CASCADE",
    "d": "SET DEFAULT",
    "n": "SET NULL",
    "r": "RESTRICT",
}
_TYPE_LABEL = {"int4": "integer", "int8": "bigint", "bool": "boolean"}


def render(schema: dict[str, Any]) -> str:
    tables = schema["tables"]
    if not tables:
        raise DbtoolError("The local public schema has no tables. Apply the migrations first.")

    lines = [
        "# V1 database schema",
        "",
        "Generated from the applied PostgreSQL schema by `python scripts/erd.py`.",
        "Relationship labels read from the child foreign key to the parent key and show the deletion rule.",
        "",
        "```mermaid",
        "erDiagram",
    ]
    columns: dict[str, list[str]] = {table: [] for table in tables}
    for column in schema["columns"]:
        data_type = _TYPE_LABEL.get(column["typname"], column["typname"])
        keys = ", ".join(
            name
            for name, active in (("PK", column["primary_key"]), ("FK", column["foreign_key"]))
            if active
        )
        columns[column["relname"]].append(f"        {data_type} {column['attname']} {keys}".rstrip())
    for table, attributes in columns.items():
        lines.extend([f"    {table} {{", *attributes, "    }"])
    for key in schema["foreign_keys"] or []:
        child = "o|" if key["unique_child"] else "o{"
        parent = "|o" if key["optional_parent"] else "||"
        delete_rule = _DELETE[key["on_delete"]]
        label = f"{key['child_columns']} to {key['parent_columns']}, ON DELETE {delete_rule}"
        lines.append(f'    {key["parent"]} {parent}--{child} {key["child"]} : "{label}"')
    return "\n".join([*lines, "```", ""])


def main(root: Path = ROOT) -> int:
    try:
        target, _ = select_target(root, os.environ, remote=False)
        connection = Psql(target, os.environ)
        schema = json.loads(connection.run(target.database, ["-c", CATALOG], "Read local schema"))
        output = root / "docs/erd/erd-v1.md"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(render(schema), encoding="utf-8", newline="\n")
    except (DbtoolError, OSError, ValueError) as error:
        message = str(error) if isinstance(error, DbtoolError) else "Cannot generate the ERD."
        sys.stderr.write(f"erd: {message}\n")
        return 1
    sys.stdout.write("Wrote docs/erd/erd-v1.md.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
