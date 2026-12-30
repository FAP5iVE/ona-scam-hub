from app.config import Settings
from app.db.database import Database
from app.domain.keys import lookup_key


async def test_every_seed_key_matches_postgres_and_python(
    seeded_database: Database, database_settings: Settings
) -> None:
    key = database_settings.IDENTIFIER_HMAC_KEY.get_secret_value()
    async with seeded_database.connection() as connection:
        rows = await connection.execute(
            """
            SELECT id, type, normalized_value, lookup_key,
                public.hmac(convert_to(type || ':' || normalized_value, 'UTF8'), %(key)s, 'sha256')
            FROM public.identifiers ORDER BY id
            """,
            {"key": key.encode()},
        )
        identifiers = await rows.fetchall()

    assert identifiers
    assert {kind for _, kind, _, _, _ in identifiers} == {"phone", "email", "social", "website"}
    for identifier_id, kind, normalized, saved, computed in identifiers:
        assert saved == computed == lookup_key(kind, normalized, key), (
            f"Lookup key differs for identifier {identifier_id}"
        )
