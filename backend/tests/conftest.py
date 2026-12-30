import asyncio
import logging
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from secrets import token_hex

import pytest

from app.config import Settings
from app.db.database import Database
from tests.database_setup import rebuild_scratch, reset_rows


@pytest.fixture
def synthetic_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://127.0.0.1:1/ona_test")
    for name in ("IDENTIFIER_HMAC_KEY", "JWT_SECRET", "PROXY_SHARED_SECRET"):
        monkeypatch.setenv(name, token_hex(32))


@pytest.fixture
def isolated_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    root = logging.getLogger()
    previous = root.level
    monkeypatch.setattr(root, "handlers", [])
    monkeypatch.setattr(logging.getLogger("uvicorn.access"), "disabled", False)
    for name in ("uvicorn", "uvicorn.error"):
        server = logging.getLogger(name)
        monkeypatch.setattr(server, "handlers", [logging.StreamHandler()])
        monkeypatch.setattr(server, "propagate", False)
        monkeypatch.setattr(server, "level", server.level)
    try:
        yield
    finally:
        root.setLevel(previous)


def pytest_asyncio_loop_factories() -> dict[str, type[asyncio.SelectorEventLoop]]:
    return {"selector": asyncio.SelectorEventLoop}


@pytest.fixture(scope="session")
def database_settings() -> Settings:
    settings = {
        "DATABASE_URL": rebuild_scratch(),
        "ENV": "test",
        "IDENTIFIER_HMAC_KEY": token_hex(32),
        "JWT_SECRET": token_hex(32),
        "PROXY_SHARED_SECRET": token_hex(32),
    }
    return Settings(_env_file=None, **settings)


@pytest.fixture
async def database(database_settings: Settings) -> AsyncIterator[Database]:
    pool = Database(database_settings)
    await pool.open()
    try:
        async with pool.transaction() as connection:
            await reset_rows(connection)
        yield pool
    finally:
        await pool.close()


@pytest.fixture
async def seeded_database(
    database: Database, database_settings: Settings
) -> AsyncIterator[Database]:
    subprocess.run(
        [sys.executable, "scripts/dbtool.py", "seed"],
        cwd=Path(__file__).resolve().parents[2],
        env={
            **os.environ,
            "DATABASE_URL": database_settings.DATABASE_URL.get_secret_value(),
            "IDENTIFIER_HMAC_KEY": database_settings.IDENTIFIER_HMAC_KEY.get_secret_value(),
        },
        check=True,
    )
    try:
        yield database
    finally:
        async with database.transaction() as connection:
            await reset_rows(connection)
