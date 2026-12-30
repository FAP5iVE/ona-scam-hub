import asyncio
from datetime import UTC, datetime

import pytest

from app.config import Settings
from app.db.database import Database
from app.domain.enums import IdentifierStatus, IdentifierType
from app.domain.keys import lookup_key
from app.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.repositories.identifiers import IdentifiersRepository
from app.repositories.reports import ReportsRepository


async def test_concurrent_identifier_inserts_share_one_row(database: Database) -> None:
    async def insert() -> int:
        async with database.transaction() as connection:
            row = await IdentifiersRepository(connection).get_or_create(
                IdentifierType.WEBSITE, "race.example.test", b"r" * 32
            )
            return row.id

    first, second = await asyncio.gather(insert(), insert())
    assert first == second
    async with database.transaction() as connection:
        repository = IdentifiersRepository(connection)
        public = await repository.get_by_lookup_key(b"r" * 32)
        assert public is not None and public.identifier_id == first
        assert not hasattr(public, "normalized_value") and not hasattr(public, "lookup_key")
        full = await repository.get_full_by_id(first)
        assert full is not None and full.normalized_value == "race.example.test"
        assert await repository.get_full_by_id(-1) is None
        assert await repository.get_by_lookup_key(b"x" * 32) is None
        with pytest.raises(ValidationDomainError):
            async with connection.transaction():
                await repository.get_or_create(IdentifierType.WEBSITE, "invalid.example.test", b"x")


async def test_identifier_update_and_masked_keyset(
    seeded_database: Database, database_settings: Settings
) -> None:
    async with seeded_database.transaction() as connection:
        repository = IdentifiersRepository(connection)
        flags = await repository.list_feed_masked(2)
        assert len(flags) == 2
        assert all(flag.masked_identifier.startswith("+265 ******") for flag in flags)
        last = flags[-1]
        next_page = await repository.list_feed_masked(2, (last.last_flagged_at, last.identifier_id))
        assert len(next_page) == 1 and next_page[0].identifier_id not in {
            flag.identifier_id for flag in flags
        }
        final = next_page[0]
        assert (
            await repository.list_feed_masked(2, (final.last_flagged_at, final.identifier_id)) == []
        )
        key = lookup_key(
            IdentifierType.PHONE,
            "+265000000201",
            database_settings.IDENTIFIER_HMAC_KEY.get_secret_value(),
        )
        public = await repository.get_by_lookup_key(key)
        assert public is not None
        status = dict(
            status=IdentifierStatus.PENDING_REVIEW,
            cycle=1,
            report_count=1,
            anomaly_hold=False,
            status_changed_at=datetime.now(UTC),
            last_flagged_at=None,
        )
        updated = await repository.set_status_fields(public.identifier_id, **status)
        assert updated.status == "PENDING_REVIEW"
        with pytest.raises(NotFoundError):
            await repository.set_status_fields(-1, **status)


async def test_report_lifecycle_and_failed_tag_rollback(database: Database) -> None:
    async with database.transaction() as connection:
        cursor = await connection.execute("""
            INSERT INTO public.users (phone_normalized, password_hash, role, created_at,
                phone_verified_at)
            VALUES ('+265000000801', 'synthetic-hash', 'reporter', now() - interval '7
                days', now()),
                ('+265000000802', 'synthetic-hash', 'moderator', now() - interval '7 days', now())
            RETURNING id
        """)
        (reporter,), (moderator,) = await cursor.fetchall()
        cursor = await connection.execute(
            "SELECT id FROM public.tags WHERE code = 'payment_request'"
        )
        (tag,) = await cursor.fetchone()
        identifier = await IdentifiersRepository(connection).get_or_create(
            IdentifierType.WEBSITE, "report.example.test", b"p" * 32
        )
        repo = ReportsRepository(connection)
        metadata = dict(reporter_id=reporter, identifier_id=identifier.id, cycle=1, channel="sms")
        with pytest.raises(ValidationDomainError):
            await repo.create_with_tags(**metadata, tag_ids=[])
        with pytest.raises(NotFoundError):
            await repo.create_with_tags(**metadata, tag_ids=[-1])
        assert await repo.list_by_reporter(reporter, 5) == []
        first = await repo.create_with_tags(**metadata, tag_ids=[tag])
        with pytest.raises(ConflictError, match="active report"):
            await repo.create_with_tags(**metadata, tag_ids=[tag])
        assert await repo.get(first.id) == first and await repo.get(-1) is None
        assert await repo.retract(first.id, moderator) is None
        await connection.execute(
            """
            UPDATE public.reports SET status = 'rejected', reviewed_by = %(staff)s,
                reviewed_at = now(), review_note = 'Synthetic decision'
            WHERE id = %(id)s
            """,
            {"staff": moderator, "id": first.id},
        )
        second = await repo.create_with_tags(**metadata, tag_ids=[tag])
        assert await repo.list_counting_for_identifier(identifier.id) == [second]
        assert await repo.list_counting_for_identifier(-1) == []
        assert await repo.list_by_reporter(reporter, 1, (second.created_at, second.id)) == [
            await repo.get(first.id)
        ]
        await connection.execute(
            "UPDATE public.users SET phone_verified_at = NULL WHERE id = %(id)s", {"id": reporter}
        )
        assert await repo.list_counting_for_identifier(identifier.id) == []
        retracted = await repo.retract(second.id, reporter)
        assert retracted is not None and retracted.status == "retracted"
        assert await repo.retract(second.id, reporter) is None
        third = await repo.create_with_tags(**metadata, tag_ids=[tag])
        assert await repo.mark_superseded_for_identifier(identifier.id) == 1
        assert await repo.mark_superseded_for_identifier(identifier.id) == 0
        superseded = await repo.get(third.id)
        assert superseded is not None and superseded.status == "superseded"
