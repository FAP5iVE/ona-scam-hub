from unittest.mock import Mock

import pytest

from app.db.database import Database
from app.exceptions import UnavailableError
from app.settings_cache import SettingsCache


async def test_settings_reload_at_exactly_sixty_seconds(database: Database) -> None:
    clock = Mock(return_value=10.0)
    cache = SettingsCache(database, clock=clock)
    params = {"key": "cache_probe"}
    async with database.transaction() as connection:
        await connection.execute(
            """
            INSERT INTO public.app_settings (key, value, description)
            VALUES (%(key)s, 1, 'Synthetic cache check')
            """,
            params,
        )
    try:
        assert await cache.get("cache_probe") == 1
        async with database.transaction() as connection:
            await connection.execute(
                "UPDATE public.app_settings SET value = 2 WHERE key = %(key)s", params
            )
        clock.return_value = 69.999
        assert await cache.get("cache_probe") == 1
        clock.return_value = 70.0
        assert await cache.get("cache_probe") == 2
    finally:
        async with database.transaction() as connection:
            await connection.execute("DELETE FROM public.app_settings WHERE key = %(key)s", params)


async def test_no_fallback_for_missing_or_expired_settings(database: Database) -> None:
    clock = Mock(return_value=0.0)
    cache = SettingsCache(database, clock=clock)
    with pytest.raises(UnavailableError):
        await cache.get("absent")
    assert await cache.get("otp_max_attempts") > 0
    await database.close()
    clock.return_value = 60.0
    with pytest.raises(UnavailableError):
        await cache.get("otp_max_attempts")
