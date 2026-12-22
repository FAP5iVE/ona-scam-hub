import logging
from collections.abc import Iterator
from secrets import token_hex

import pytest

from app.config import Settings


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
