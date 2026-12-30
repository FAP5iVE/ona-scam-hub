import json
from functools import cache
from pathlib import Path

from app.domain.enums import IdentifierStatus

_PUBLIC_COPY = Path(__file__).resolve().parents[3] / "shared" / "public-copy.json"


@cache
def _messages() -> dict[str, str]:
    return json.loads(_PUBLIC_COPY.read_text(encoding="utf-8"))


def status_message(status: IdentifierStatus) -> str:
    public_status = IdentifierStatus.UNKNOWN if status is IdentifierStatus.DELISTED else status
    return _messages()[public_status]
