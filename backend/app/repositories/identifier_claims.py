from dataclasses import dataclass

from psycopg import AsyncConnection

from app.exceptions import ConflictError
from app.repositories.base import BaseRepository


@dataclass(frozen=True, slots=True)
class VerifiedClaim:
    id: int
    user_id: int


class IdentifierClaimsRepository(BaseRepository[VerifiedClaim]):
    def __init__(self, connection: AsyncConnection) -> None:
        super().__init__(connection, VerifiedClaim)

    async def verify(self, identifier_id: int, user_id: int) -> int:
        """Require a successful scoped proof and the caller's identifier-row lock."""
        parameters = {"identifier_id": identifier_id, "user_id": user_id}
        verified = await self.fetch_one(
            """
            SELECT id, user_id FROM public.identifier_claims
            WHERE identifier_id = %(identifier_id)s AND status = 'verified'
            """,
            parameters,
        )
        if verified is not None:
            if verified.user_id != user_id:
                raise ConflictError()
            return verified.id

        claim = await self.execute_returning(
            """
            INSERT INTO public.identifier_claims (identifier_id, user_id, status, verified_at)
            VALUES (%(identifier_id)s, %(user_id)s, 'verified', clock_timestamp())
            ON CONFLICT (identifier_id, user_id) WHERE status IN ('pending', 'verified')
            DO UPDATE SET status = 'verified', verified_at = clock_timestamp()
            RETURNING id, user_id
            """,
            parameters,
        )
        return claim.id
