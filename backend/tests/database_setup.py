import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from urllib.parse import urlsplit

from psycopg import AsyncConnection, ProgrammingError, sql
from psycopg.conninfo import conninfo_to_dict
from pydantic import SecretStr

_ROOT = Path(__file__).resolve().parents[2]
# Keep audit history until the scratch database is rebuilt for the next test session.
MUTABLE_TABLES = (
    "users",
    "identifiers",
    "identifier_claims",
    "reports",
    "report_tags",
    "otp_codes",
    "refresh_tokens",
    "merchants",
    "merchant_verifications",
    "appeals",
    "reviews",
    "review_tags",
    "review_replies",
    "evidence_files",
    "rate_limit_counters",
)


def scratch_url(environment: Mapping[str, str]) -> SecretStr:
    """Accept only the local test environment prepared by scripts/check."""
    url = environment.get("TEST_DATABASE_URL", "")
    refusal = "Run scripts/check with --scratch-db and an isolated local TEST_DATABASE_URL"
    if (
        not url
        or environment.get("ENV") != "test"
        or environment.get("DATABASE_URL") != url
        or environment.get("DB_NAME")
        or any(key.upper().startswith("PG") for key in environment)
    ):
        raise ValueError(refusal)
    try:
        address = urlsplit(url)
        port = address.port
        options = conninfo_to_dict(url)
    except (ValueError, ProgrammingError):
        raise ValueError(refusal) from None
    name = address.path.removeprefix("/")
    if (
        address.scheme not in {"postgresql", "postgres"}
        or address.hostname not in {"localhost", "127.0.0.1", "::1"}
        or address.hostname != options.get("host")
        or port == 0
        or address.query
        or address.fragment
        or not re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]{0,62}", name)
        or options.get("dbname") != name
        or name.lower() in {"postgres", "template0", "template1", "ona_dev"}
    ):
        raise ValueError(refusal)
    return SecretStr(url)


def rebuild_scratch() -> SecretStr:
    target = scratch_url(os.environ)
    subprocess.run(
        [sys.executable, "scripts/dbtool.py", "rebuild"],
        cwd=_ROOT,
        check=True,
        env=dict(os.environ, DATABASE_URL=target.get_secret_value()),
    )
    return target


async def reset_rows(connection: AsyncConnection) -> None:
    tables = await connection.execute(
        """
        SELECT tablename FROM pg_catalog.pg_tables
        WHERE schemaname = 'public'
          AND tablename = ANY(%(mutable_tables)s)
        ORDER BY tablename
        """,
        {"mutable_tables": list(MUTABLE_TABLES)},
    )
    names = [sql.Identifier("public", name) for (name,) in await tables.fetchall()]
    if names:
        # Reused business IDs would make older audit rows appear to describe fresh fixtures.
        await connection.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(", ").join(names)))
