import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

from app.exceptions import ERROR_CODES

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_EVENTS = frozenset(
    {
        "health_checked",
        "rate_limit_account",
        "rate_limit_cleanup_unavailable",
        "rate_limit_ip",
        "rate_limit_phone",
        "rate_limit_phone_ip",
        "request_failed",
        "unexpected_error",
    }
)
_LOGGERS = frozenset(
    {
        "root",
        "app.main",
        "app.api.routers.health",
        "app.api.error_handlers",
        "app.middleware.rate_limit",
        "uvicorn",
        "uvicorn.error",
        "httpx",
    }
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # Arbitrary log arguments and tracebacks may contain credentials or request bodies.
        event = record.msg if isinstance(record.msg, str) and record.msg in _EVENTS else "redacted"
        fields: dict[str, str | int | None] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name if record.name in _LOGGERS else "external",
            "message": event,
            "request_id": request_id.get(),
        }
        if event == "request_failed" and record.name == "app.api.error_handlers":
            code = getattr(record, "error_code", None)
            status = getattr(record, "http_status", None)
            if isinstance(code, str) and code in ERROR_CODES and type(status) is int:
                fields.update(error_code=code, http_status=status)
        if event == "health_checked" and record.name == "app.api.routers.health":
            database = getattr(record, "database", None)
            migration = getattr(record, "migration_version", None)
            if database in ("up", "down") and (migration is None or type(migration) is int):
                fields.update(database=database, migration_version=migration)
        return json.dumps(fields)


def configure_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    try:
        root.setLevel(level)
    except ValueError:
        raise ValueError("Invalid LOG_LEVEL") from None
    for stream in root.handlers.copy():
        if stream.name == "ona-json":
            root.removeHandler(stream)
            stream.close()
    output = logging.StreamHandler()
    output.name = "ona-json"
    output.setFormatter(JsonFormatter())
    root.addHandler(output)

    logging.getLogger("uvicorn.access").disabled = True
    # Uvicorn's default stderr sink would otherwise print unfiltered tracebacks.
    for name in ("uvicorn", "uvicorn.error"):
        server = logging.getLogger(name)
        server.handlers.clear()
        server.propagate = True
        server.setLevel(logging.NOTSET)
