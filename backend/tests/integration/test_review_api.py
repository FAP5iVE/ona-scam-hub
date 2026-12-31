import asyncio

import httpx
import pytest

from app.config import Settings
from app.domain.enums import UserRole
from tests.integration.test_merchant_api import (
    _account,
    _create,
    _error,
    _request,
    _verify,
)
from tests.integration.test_merchant_api import merchant_api as merchant_api
from tests.integration.test_merchant_verification_api import (
    _claim as _claim_verification,
)
from tests.integration.test_merchant_verification_api import (
    _decide as _decide_verification,
)
from tests.integration.test_merchant_verification_api import (
    _submit as _submit_verification,
)

_API = "/api/v1"
_SHOP = f"{_API}/merchants/synthetic-shop/reviews"
_KIND = {"kind": "review_comment"}


async def _tag(client: httpx.AsyncClient, kind: str) -> str:
    response = await client.get(f"{_API}/tags", params={"kind": kind})
    assert response.status_code == 200
    return response.json()["items"][0]["id"]


async def _review(client: httpx.AsyncClient, reviewer: dict[str, str], **changes) -> httpx.Response:
    return await client.post(
        _SHOP,
        headers=reviewer,
        json={"rating": 4, "tag_ids": [await _tag(client, "review")], **changes},
    )


async def _claim(client: httpx.AsyncClient, staff: dict[str, str]) -> dict:
    response = await client.post(f"{_API}/mod/queue/claim", headers=staff, json=_KIND)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    claim = response.json()
    assert claim["kind"] == "review_comment"
    assert set(claim["details"]) == {
        "kind",
        "merchant_slug",
        "merchant_name",
        "rating",
        "tag_labels",
        "comment",
        "created_at",
    }
    return claim


async def _decide(
    client: httpx.AsyncClient, staff: dict[str, str], claim: dict, decision: str
) -> httpx.Response:
    return await client.post(
        f"{_API}/mod/reviews/{claim['id']}/decision",
        headers=staff,
        json={
            "decision": decision,
            "claim_token": claim["claim_token"],
            "note": "Synthetic review decision",
        },
    )


async def test_review_rules_are_atomic_and_public_output_has_no_reviewer(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000921")
    reviewer_id, reviewer = await _account(
        pool, database_settings, "+265000000922", UserRole.REPORTER
    )
    _, moderator = await _account(pool, database_settings, "+265000000923", UserRole.MODERATOR)
    await _create(client, owner)
    _error(await _review(client, {}), 401, "auth_invalid")
    _error(await _review(client, moderator), 403, "forbidden")
    _error(await _review(client, owner), 403, "own_shop")
    tag = await _tag(client, "review")
    for changes in (
        {"rating": 0},
        {"rating": 6},
        {"rating": True},
        {"tag_ids": []},
        {"tag_ids": [tag, tag]},
        {"tag_ids": [await _tag(client, "scam")]},
        {"tag_ids": ["999999"]},
        {"comment": "x" * 281},
    ):
        _error(await _review(client, reviewer, **changes), 422, "validation_error")
    _error(
        await client.post(
            f"{_API}/merchants/missing-shop/reviews",
            headers=reviewer,
            json={"rating": 4, "tag_ids": [tag]},
        ),
        404,
        "not_found",
    )
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.tags SET active = false WHERE id = %(tag)s", {"tag": int(tag)}
        )
    _error(await _review(client, reviewer, tag_ids=[tag]), 422, "validation_error")
    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.tags SET active = true WHERE id = %(tag)s", {"tag": int(tag)}
        )
    concurrent = await asyncio.gather(_review(client, reviewer), _review(client, reviewer))
    assert sorted(response.status_code for response in concurrent) == [201, 409]
    created = next(response for response in concurrent if response.status_code == 201)
    _error(
        next(response for response in concurrent if response.status_code == 409),
        409,
        "duplicate_review",
    )
    assert created.headers["Cache-Control"] == "no-store"
    review = created.json()
    assert set(review) == {"id", "rating", "tags", "created_at"}
    assert review["rating"] == 4
    assert [tag["id"] for tag in review["tags"]] == [tag]
    assert (await client.get(_SHOP)).json() == {"items": [review], "next_cursor": None}
    async with pool.connection() as connection:
        cursor = await connection.execute(
            "SELECT reviewer_id, comment_status, comment FROM public.reviews"
        )
        assert await cursor.fetchall() == [(reviewer_id, "none", None)]
        cursor = await connection.execute("SELECT count(*) FROM public.review_tags")
        assert await cursor.fetchone() == (1,)


async def test_pending_comment_is_private_until_accepted_and_rejected_text_never_public(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000921")
    _, reviewer = await _account(pool, database_settings, "+265000000922", UserRole.REPORTER)
    _, other = await _account(pool, database_settings, "+265000000923", UserRole.REPORTER)
    moderator_id, moderator = await _account(
        pool, database_settings, "+265000000924", UserRole.MODERATOR
    )
    _, admin = await _account(pool, database_settings, "+265000000925", UserRole.ADMIN)
    await _create(client, owner)
    first = await _review(client, reviewer, comment="Synthetic pending first comment")
    second = await _review(client, other, comment="Synthetic pending second comment")
    assert first.status_code == second.status_code == 201
    assert "comment" not in first.json() and "comment" not in second.json()
    assert all("comment" not in review for review in (await client.get(_SHOP)).json()["items"])
    first_claim = await _claim(client, moderator)
    assert first_claim["id"] == first.json()["id"]
    assert first_claim["details"]["comment"] == "Synthetic pending first comment"
    assert first_claim["details"]["merchant_slug"] == "synthetic-shop"
    second_claim = await _claim(client, admin)
    assert second_claim["id"] == second.json()["id"]
    _error(await _decide(client, {}, first_claim, "accept"), 401, "auth_invalid")
    _error(await _decide(client, reviewer, first_claim, "accept"), 403, "forbidden")
    _error(await _decide(client, admin, first_claim, "accept"), 409, "claim_conflict")
    _error(
        await _decide(client, moderator, {**first_claim, "id": "999999"}, "accept"),
        404,
        "not_found",
    )
    assert (await _decide(client, moderator, first_claim, "accept")).status_code == 204
    assert (await _decide(client, admin, second_claim, "reject")).status_code == 204
    _error(await _decide(client, moderator, first_claim, "reject"), 409, "claim_conflict")
    public = {review["id"]: review for review in (await client.get(_SHOP)).json()["items"]}
    assert public[first_claim["id"]]["comment"] == first_claim["details"]["comment"]
    assert "comment" not in public[second_claim["id"]]
    assert all(
        "reviewer_id" not in review and "review_note" not in review for review in public.values()
    )
    assert (
        await client.post(f"{_API}/mod/queue/claim", headers=moderator, json=_KIND)
    ).status_code == 204
    async with pool.connection() as connection:
        cursor = await connection.execute(
            """
            SELECT review.reviewed_by, review.review_note, audit.actor_id
            FROM public.reviews AS review JOIN public.audit_log AS audit
              ON audit.target_type = 'reviews' AND audit.target_id = review.id
            WHERE review.id = %(id)s AND audit.action = 'update'
            ORDER BY audit.id DESC LIMIT 1
            """,
            {"id": int(first_claim["id"])},
        )
        assert await cursor.fetchone() == (moderator_id, "Synthetic review decision", moderator_id)


async def test_only_shop_owner_can_reply_once_and_removed_reviews_are_hidden(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000921")
    _, other_shop = await _account(pool, database_settings, "+265000000922")
    _, reviewer = await _account(pool, database_settings, "+265000000923", UserRole.REPORTER)
    await _create(client, owner)
    await _create(client, other_shop, slug="other-shop")
    review = (await _review(client, reviewer, comment=" ")).json()
    assert "comment" not in review
    path = f"{_API}/reviews/{review['id']}/reply"
    body = {"text": "Synthetic reply"}
    _error(await client.post(path, json=body), 401, "auth_invalid")
    _error(await client.post(path, headers=reviewer, json=body), 403, "forbidden")
    _error(await client.post(path, headers=other_shop, json=body), 403, "forbidden")
    _error(await client.post(path, headers=owner, json={"text": " "}), 422, "validation_error")
    _error(
        await client.post(f"{_API}/reviews/999999/reply", headers=owner, json=body),
        404,
        "not_found",
    )
    replied = await asyncio.gather(
        client.post(path, headers=owner, json=body),
        client.post(path, headers=owner, json=body),
    )
    assert sorted(response.status_code for response in replied) == [204, 409]
    _error(next(response for response in replied if response.status_code == 409), 409, "conflict")
    public = (await client.get(_SHOP)).json()["items"]
    assert public == [{**review, "reply": body["text"]}]
    async with pool.transaction() as connection:
        await connection.execute("UPDATE public.reviews SET published = false")
    assert (await client.get(_SHOP)).json() == {"items": [], "next_cursor": None}
    _error(await client.post(path, headers=owner, json=body), 404, "not_found")


async def test_review_keyset_is_ordered_deterministic_and_bound_to_merchant(
    merchant_api, database_settings: Settings
) -> None:
    client, pool, _ = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000921")
    _, first = await _account(pool, database_settings, "+265000000922", UserRole.REPORTER)
    _, second = await _account(pool, database_settings, "+265000000923", UserRole.REPORTER)
    _, third = await _account(pool, database_settings, "+265000000924", UserRole.REPORTER)
    _, other_shop = await _account(pool, database_settings, "+265000000925")
    await _create(client, owner)
    await _create(client, other_shop, slug="other-shop")
    ids = [(await _review(client, reporter)).json()["id"] for reporter in (first, second, third)]
    async with pool.transaction() as connection:
        await connection.execute("UPDATE public.reviews SET created_at = '2026-12-20T09:00:00Z'")
    page = (await client.get(_SHOP, params={"limit": 1})).json()
    assert [review["id"] for review in page["items"]] == [ids[2]]
    cursor = page["next_cursor"]
    assert cursor
    _error(
        await client.get(f"{_API}/merchants/other-shop/reviews", params={"cursor": cursor}),
        400,
        "invalid_cursor",
    )
    _error(
        await client.get(_SHOP, params={"cursor": "bad"}),
        400,
        "invalid_cursor",
    )
    _error(await client.get(f"{_API}/merchants/missing-shop/reviews"), 404, "not_found")
    tail = (await client.get(_SHOP, params={"limit": 2, "cursor": cursor})).json()
    assert [review["id"] for review in tail["items"]] == [ids[1], ids[0]]
    assert tail["next_cursor"] is None


@pytest.mark.parametrize("approve_first", [True, False])
async def test_trusted_requires_business_verification_and_qualifying_published_ratings(
    merchant_api, database_settings: Settings, approve_first: bool
) -> None:
    client, pool, sender = merchant_api
    _, owner = await _account(pool, database_settings, "+265000000921")
    _, moderator = await _account(pool, database_settings, "+265000000922", UserRole.MODERATOR)
    await _create(client, owner)
    assert (await _request(client, owner)).status_code == 202
    assert (await _verify(client, owner, sender.deliveries[-1][1])).status_code == 200
    assert (await _submit_verification(client, owner)).status_code == 202
    verification = await _claim_verification(client, moderator)
    if approve_first:
        accepted = await _decide_verification(client, moderator, verification, "accept")
        assert accepted.status_code == 204

    review_ids = []
    for number, rating in enumerate([5, 5, 5, 4, 4, 4, 1], start=930):
        _, reviewer = await _account(
            pool, database_settings, f"+265000000{number}", UserRole.REPORTER
        )
        created = await _review(client, reviewer, rating=rating)
        assert created.status_code == 201
        review_ids.append(int(created.json()["id"]))
        profile = (await client.get(f"{_API}/merchants/synthetic-shop")).json()
        if number == 933:
            assert profile["badge"] == ("business_verified" if approve_first else "phone_verified")
            assert profile["rating_summary"] == {"review_count": 4, "average_rating": 4.75}
        if number == 934 and not approve_first:
            assert profile["badge"] == "phone_verified"
            accepted = await _decide_verification(client, moderator, verification, "accept")
            assert accepted.status_code == 204
            profile = (await client.get(f"{_API}/merchants/synthetic-shop")).json()
        if number == 934:
            assert profile["badge"] == "trusted"
            assert profile["rating_summary"] == {"review_count": 5, "average_rating": 4.6}
        if number == 935:
            assert profile["badge"] == "trusted"
            assert profile["rating_summary"] == {"review_count": 6, "average_rating": 4.5}
            async with pool.transaction() as connection:
                await connection.execute(
                    "UPDATE public.reviews SET published = false WHERE id = %(id)s",
                    {"id": review_ids[0]},
                )
            for path, headers in [("synthetic-shop", {}), ("me", owner)]:
                fresh = (await client.get(f"{_API}/merchants/{path}", headers=headers)).json()
                assert fresh["badge"] == "business_verified"
            async with pool.transaction() as connection:
                await connection.execute(
                    "UPDATE public.reviews SET published = true WHERE id = %(id)s",
                    {"id": review_ids[0]},
                )
    assert profile["badge"] == "business_verified"
    assert profile["rating_summary"] == {"review_count": 7, "average_rating": 4.0}

    async with pool.transaction() as connection:
        await connection.execute(
            "UPDATE public.reviews SET published = false WHERE id = %(id)s",
            {"id": int(created.json()["id"])},
        )
    profile = (await client.get(f"{_API}/merchants/synthetic-shop")).json()
    assert profile["rating_summary"] == {"review_count": 6, "average_rating": 4.5}
    assert profile["badge"] == "trusted"
    assert (await client.get(f"{_API}/merchants/me", headers=owner)).json()["badge"] == "trusted"
    assert "verification_status" not in profile
