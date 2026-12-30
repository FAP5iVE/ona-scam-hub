import httpx
import pytest

from app.config import Settings
from app.db.database import Database
from app.db.session_context import set_session_context
from app.main import create_app
from app.repositories.audit import AuditRepository

pytestmark = pytest.mark.usefixtures("isolated_logging")


async def test_public_references_filter_active_rows_and_return_only_contract_fields(
    database_settings: Settings,
) -> None:
    app = create_app(database_settings)
    async with app.router.lifespan_context(app):
        pool = app.state.database
        async with pool.transaction() as connection:
            await connection.execute(
                """
                INSERT INTO public.tags (kind, code, label, active)
                VALUES ('scam', 'bp05_hidden_tag', 'Synthetic hidden tag', false)
                """
            )
            await connection.execute(
                """
                INSERT INTO public.brands (name, kind, active)
                VALUES ('Synthetic hidden institution', 'bank', false)
                """
            )
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://example.test"
            ) as client:
                tags = await client.get("/api/v1/tags")
                review_tags = await client.get("/api/v1/tags", params={"kind": "review"})
                invalid = await client.get("/api/v1/tags", params={"kind": "invalid"})
                brands = await client.get("/api/v1/brands")
            assert tags.status_code == review_tags.status_code == brands.status_code == 200
            assert (
                invalid.status_code == 422 and invalid.json()["error"]["code"] == "validation_error"
            )
            tag_rows = tags.json()["items"]
            assert tag_rows and tag_rows == sorted(
                tag_rows, key=lambda row: (row["label"], int(row["id"]))
            )
            assert all(set(row) == {"id", "kind", "code", "label"} for row in tag_rows)
            assert all(row["code"] != "bp05_hidden_tag" for row in tag_rows)
            assert review_tags.json()["items"] == [
                row for row in tag_rows if row["kind"] == "review"
            ]
            brand_rows = brands.json()["items"]
            assert brand_rows and brand_rows == sorted(
                brand_rows, key=lambda row: (row["name"], int(row["id"]))
            )
            assert all(set(row) == {"id", "name"} for row in brand_rows)
            assert all(row["name"] != "Synthetic hidden institution" for row in brand_rows)
        finally:
            async with pool.transaction() as connection:
                await connection.execute("DELETE FROM public.tags WHERE code = 'bp05_hidden_tag'")
                await connection.execute(
                    "DELETE FROM public.brands WHERE name = 'Synthetic hidden institution'"
                )


async def test_audit_repository_keyset_handles_timestamp_ties_and_filters(
    database: Database,
) -> None:
    async with database.transaction() as connection:
        await set_session_context(connection, actor_id=8505, request_id="synthetic-bp05-request")
        await connection.execute(
            """
            INSERT INTO public.users (phone_normalized, password_hash)
            VALUES (%(first)s, %(encoded)s), (%(second)s, %(encoded)s)
            """,
            {
                "first": "+265000000505",
                "second": "+265000000506",
                "encoded": "synthetic audit probe",
            },
        )
        await connection.execute(
            "UPDATE public.users SET is_active = false WHERE phone_normalized = %(phone)s",
            {"phone": "+265000000505"},
        )
        audit = AuditRepository(connection)
        first = await audit.list_page(limit=1, action="insert", target_type="users", actor_id=8505)
        (newest,) = first
        (older,) = await audit.list_page(
            limit=1,
            before=(newest.occurred_at, newest.id),
            action="insert",
            target_type="users",
            actor_id=8505,
        )
        assert newest.occurred_at == older.occurred_at and newest.id > older.id
        assert newest.request_id == older.request_id == "synthetic-bp05-request"
        assert (
            await audit.list_page(
                limit=1,
                before=(older.occurred_at, older.id),
                action="insert",
                target_type="users",
                actor_id=8505,
            )
            == []
        )
        assert await audit.list_page(limit=1, target_type="identifiers", actor_id=8505) == []
        (update,) = await audit.list_page(limit=1, action="update", actor_id=8505)
        assert update.target_id == older.target_id
