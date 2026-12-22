import json
import logging
from datetime import UTC, datetime

import pytest

from app.logging_config import configure_logging

pytestmark = pytest.mark.usefixtures("isolated_logging")


def test_configuring_twice_emits_one_json_record(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging()
    configure_logging("WARNING")
    logger = logging.getLogger("app.main")
    logger.info("health_checked")
    logger.warning("health_checked")
    entry = json.loads(capsys.readouterr().err)
    assert datetime.fromisoformat(entry.pop("timestamp")).tzinfo == UTC
    assert entry == {
        "level": "WARNING",
        "logger": "app.main",
        "message": "health_checked",
        "request_id": None,
    }


def test_raw_messages_arguments_and_exceptions_are_private(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("DEBUG")
    logger = logging.getLogger("app.main")
    try:
        raise RuntimeError("synthetic private detail")
    except RuntimeError:
        logger.exception(
            "synthetic private detail %s", "synthetic value", extra={"body": "synthetic"}
        )
    logging.getLogger("uvicorn.access").info("synthetic query string")
    logging.getLogger("uvicorn.error").warning("synthetic error")
    logging.getLogger("synthetic name").warning("synthetic user text")
    emitted = capsys.readouterr().err
    assert "synthetic" not in emitted
    records = [json.loads(line) for line in emitted.splitlines()]
    assert [record["logger"] for record in records] == ["app.main", "uvicorn.error", "external"]
    assert all(record["message"] == "redacted" for record in records)


def test_invalid_level_never_installs_a_handler() -> None:
    installed = logging.getLogger().handlers.copy()
    with pytest.raises(ValueError, match="Invalid LOG_LEVEL"):
        configure_logging("invalid")
    assert logging.getLogger().handlers == installed
