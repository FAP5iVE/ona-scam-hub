"""Manual BA-04 comparison on the disposable synthetic PostgreSQL fixture."""

from statistics import median, quantiles
from time import perf_counter

import pytest

from app.config import Settings
from app.db.database import Database
from app.exceptions import AuthenticationError
from app.security.passwords import hash_password
from app.services.auth_service import login_account


async def _measure(database: Database, settings: Settings, phone: str) -> float:
    start = perf_counter()
    with pytest.raises(AuthenticationError) as result:
        async with database.transaction() as connection:
            await login_account(connection, phone, "synthetic wrong password", settings)
    elapsed_ms = (perf_counter() - start) * 1000
    assert result.value.code == "invalid_credentials"
    return elapsed_ms


async def test_invalid_login_timing(database: Database, database_settings: Settings) -> None:
    phones = {
        "unknown_phone": "+265000000982",
        "wrong_password": "+265000000981",
    }
    async with database.transaction() as connection:
        await connection.execute(
            "INSERT INTO public.users (role, phone_normalized, password_hash) "
            "VALUES ('reporter', %s, %s)",
            (phones["wrong_password"], hash_password("synthetic correct password")),
        )

    samples: dict[str, list[float]] = {scenario: [] for scenario in phones}
    for pair in range(22):
        scenarios = list(phones) if pair % 2 == 0 else list(reversed(phones))
        for scenario in scenarios:
            elapsed = await _measure(database, database_settings, phones[scenario])
            if pair >= 2:
                samples[scenario].append(elapsed)

    for scenario, values in samples.items():
        lower, upper = quantiles(values, n=4)[::2]
        print(
            f"{scenario}: n={len(values)}, median={median(values):.1f} ms, "
            f"middle half={lower:.1f}–{upper:.1f} ms"
        )
