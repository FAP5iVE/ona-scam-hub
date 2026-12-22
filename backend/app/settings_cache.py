import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

from app.db.database import Database
from app.exceptions import UnavailableError
from app.repositories.base import BaseRepository

_TTL_SECONDS = 60


@dataclass(frozen=True)
class _Setting:
    key: str
    value: int


class SettingsCache:
    """Read committed application settings before opening a service transaction."""

    def __init__(self, database: Database, *, clock: Callable[[], float] = monotonic) -> None:
        self._database = database
        self._clock = clock
        self._lock = asyncio.Lock()
        self._settings: dict[str, int] = {}
        self._expires_at = float("-inf")

    async def get(self, key: str) -> int:
        async with self._lock:
            if self._clock() >= self._expires_at:
                async with self._database.connection() as connection:
                    repository = BaseRepository(connection, _Setting)
                    rows = await repository.fetch_all("SELECT key, value FROM public.app_settings")
                self._settings = {row.key: row.value for row in rows}
                self._expires_at = self._clock() + _TTL_SECONDS
            if key not in self._settings:
                raise UnavailableError()
            return self._settings[key]
