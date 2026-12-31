from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from psycopg import AsyncConnection, sql
from psycopg.rows import dict_row

from app.domain.moderation import QUEUE_ORDER, ModerationDecision, QueueKind
from app.exceptions import ConflictError, NotFoundError


@dataclass(frozen=True, slots=True)
class QueueSpec:
    table: str
    state_column: str
    pending_status: str
    submitted_column: str
    owner: sql.SQL
    summary: str

    def query(self, template: sql.SQL) -> sql.Composed:
        return template.format(
            table=sql.Identifier("public", self.table),
            state=sql.Identifier(self.state_column),
            submitted=sql.Identifier(self.submitted_column),
            owner=self.owner,
        )


# Only register kinds whose decision endpoint is installed. Every identifier is fixed here.
QUEUE_KINDS: dict[QueueKind, QueueSpec] = {
    "appeal": QueueSpec(
        "appeals",
        "status",
        "open",
        "created_at",
        sql.SQL("queue.claimant_id"),
        "An appeal is ready for review.",
    ),
    "report": QueueSpec(
        "reports",
        "status",
        "open",
        "created_at",
        sql.SQL("queue.reporter_id"),
        "A report is ready for review.",
    ),
    "merchant_verification": QueueSpec(
        "merchant_verifications",
        "status",
        "pending",
        "submitted_at",
        sql.SQL("""(SELECT merchant.owner_id FROM public.merchants AS merchant
                     WHERE merchant.id = queue.merchant_id)"""),
        "A merchant verification is ready for review.",
    ),
    "review_comment": QueueSpec(
        "reviews",
        "comment_status",
        "pending",
        "created_at",
        sql.SQL("queue.reviewer_id"),
        "A review comment is ready for review.",
    ),
}


# Explicit projections omit account identifiers and lookup hashes.
_CASE_DETAILS: dict[QueueKind, str] = {
    "report": """
        SELECT 'report' AS kind, identifier.id::text AS identifier_id,
            identifier.type AS identifier_type, identifier.normalized_value AS identifier_value,
            report.channel, report.description, brand.name AS brand, report.created_at,
            ARRAY(SELECT tag.label FROM public.report_tags AS link
                  JOIN public.tags AS tag ON tag.id = link.tag_id
                  WHERE link.report_id = report.id ORDER BY tag.id) AS tag_labels
        FROM public.reports AS report
        JOIN public.identifiers AS identifier ON identifier.id = report.identifier_id
        LEFT JOIN public.brands AS brand ON brand.id = report.brand_id
        WHERE report.id = %(id)s
    """,
    "appeal": """
        SELECT 'appeal' AS kind, identifier.id::text AS identifier_id,
            identifier.type AS identifier_type, identifier.normalized_value AS identifier_value,
            appeal.prior_status, appeal.reason, appeal.created_at
        FROM public.appeals AS appeal
        JOIN public.identifiers AS identifier ON identifier.id = appeal.identifier_id
        WHERE appeal.id = %(id)s
    """,
    "merchant_verification": """
        SELECT 'merchant_verification' AS kind, merchant.slug AS merchant_slug,
            merchant.name AS merchant_name, verification.note, verification.submitted_at
        FROM public.merchant_verifications AS verification
        JOIN public.merchants AS merchant ON merchant.id = verification.merchant_id
        WHERE verification.id = %(id)s
    """,
    "review_comment": """
        SELECT 'review_comment' AS kind, merchant.slug AS merchant_slug,
            merchant.name AS merchant_name, review.rating, review.comment, review.created_at,
            ARRAY(SELECT tag.label FROM public.review_tags AS link
                  JOIN public.tags AS tag ON tag.id = link.tag_id
                  WHERE link.review_id = review.id ORDER BY tag.id) AS tag_labels
        FROM public.reviews AS review
        JOIN public.merchants AS merchant ON merchant.id = review.merchant_id
        WHERE review.id = %(id)s
    """,
}


@dataclass(frozen=True, slots=True)
class QueueClaim:
    id: int
    expires_at: datetime
    summary: str
    token: str = field(repr=False)
    details: dict[str, Any] = field(repr=False)


class ModerationRepository:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def counts(self, actor_id: int) -> dict[QueueKind, int]:
        counts: dict[QueueKind, int] = dict.fromkeys(QUEUE_ORDER, 0)
        for kind, spec in QUEUE_KINDS.items():
            cursor = await self._connection.execute(
                spec.query(
                    sql.SQL("""
                    SELECT count(*) FROM {table} AS queue
                    WHERE queue.{state} = %(pending)s AND {owner} <> %(actor)s
                        AND (queue.claimed_by IS NULL
                            OR queue.claim_expires_at <= clock_timestamp())
                """)
                ),
                {"pending": spec.pending_status, "actor": actor_id},
            )
            row = await cursor.fetchone()
            assert row is not None
            counts[kind] = int(row[0])
        return counts

    async def claim_next(self, kind: QueueKind, actor_id: int) -> QueueClaim | None:
        spec = QUEUE_KINDS.get(kind)
        if spec is None:
            return None
        cursor = await self._connection.execute(
            spec.query(
                sql.SQL("""
                WITH candidate AS (
                    SELECT queue.id FROM {table} AS queue
                    WHERE queue.{state} = %(pending)s AND {owner} <> %(actor)s
                        AND (queue.claimed_by IS NULL
                            OR queue.claim_expires_at <= statement_timestamp())
                    ORDER BY queue.{submitted}, queue.id
                    FOR UPDATE OF queue SKIP LOCKED LIMIT 1
                )
                UPDATE {table} AS queue
                SET claimed_by = %(actor)s, claimed_at = statement_timestamp(),
                    claim_token = NULL,
                    claim_expires_at = statement_timestamp()
                        + make_interval(mins => public._status_setting('moderator_claim_minutes'))
                FROM candidate WHERE queue.id = candidate.id
                RETURNING queue.id, queue.claim_expires_at, queue.claim_token::text
            """)
            ),
            {"pending": spec.pending_status, "actor": actor_id},
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        async with self._connection.cursor(row_factory=dict_row) as detail_cursor:
            await detail_cursor.execute(_CASE_DETAILS[kind], {"id": row[0]})
            details = await detail_cursor.fetchone()
        assert details is not None
        return QueueClaim(row[0], row[1], spec.summary, row[2], details)

    async def _lock_claim(self, spec: QueueSpec, item_id: int) -> None:
        cursor = await self._connection.execute(
            spec.query(
                sql.SQL("SELECT queue.id FROM {table} AS queue WHERE queue.id = %(id)s FOR UPDATE")
            ),
            {"id": item_id},
        )
        if await cursor.fetchone() is None:
            raise NotFoundError()

    async def release(self, kind: QueueKind, item_id: int, actor_id: int, claim_token: str) -> None:
        spec = QUEUE_KINDS.get(kind)
        if spec is None:
            raise ConflictError(code="claim_conflict")
        try:
            await self._lock_claim(spec, item_id)
        except NotFoundError:
            raise ConflictError(code="claim_conflict") from None
        cursor = await self._connection.execute(
            spec.query(
                sql.SQL("""
                UPDATE {table} AS queue
                SET claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL,
                    claim_token = NULL
                WHERE queue.id = %(id)s AND queue.{state} = %(pending)s
                    AND queue.claimed_by = %(actor)s AND queue.claim_expires_at > clock_timestamp()
                    AND queue.claim_token = %(token)s::uuid
                RETURNING queue.id
            """)
            ),
            {
                "id": item_id,
                "actor": actor_id,
                "pending": spec.pending_status,
                "token": claim_token,
            },
        )
        if await cursor.fetchone() is None:
            raise ConflictError(code="claim_conflict")

    async def decide_claim(
        self,
        kind: QueueKind,
        item_id: int,
        actor_id: int,
        claim_token: str,
        decision: ModerationDecision,
        note: str,
    ) -> None:
        spec = QUEUE_KINDS.get(kind)
        if spec is None:
            raise ConflictError(code="claim_conflict")
        await self._lock_claim(spec, item_id)
        cursor = await self._connection.execute(
            spec.query(
                sql.SQL("""
                UPDATE {table} AS queue
                SET {state} = %(decision)s, reviewed_by = %(actor)s,
                    reviewed_at = clock_timestamp(), review_note = %(note)s,
                    claimed_by = NULL, claimed_at = NULL, claim_expires_at = NULL,
                    claim_token = NULL
                WHERE queue.id = %(id)s AND queue.{state} = %(pending)s
                    AND queue.claimed_by = %(actor)s AND queue.claim_expires_at > clock_timestamp()
                    AND queue.claim_token = %(token)s::uuid
                    AND {owner} <> %(actor)s
                RETURNING queue.id
            """)
            ),
            {
                "id": item_id,
                "actor": actor_id,
                "pending": spec.pending_status,
                "decision": "accepted" if decision == "accept" else "rejected",
                "note": note,
                "token": claim_token,
            },
        )
        if await cursor.fetchone() is None:
            raise ConflictError(code="claim_conflict")
