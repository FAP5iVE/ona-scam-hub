from psycopg import AsyncConnection

from app.config import Settings
from app.cursor import CursorCodec
from app.domain.enums import UserRole
from app.exceptions import AuthenticationError, AuthorizationError, ConflictError, NotFoundError
from app.repositories.audit import AuditRepository
from app.repositories.users import Account, UsersRepository
from app.schemas.admin import AuditEvent, AuditPage


async def list_audit(
    connection: AsyncConnection,
    settings: Settings,
    *,
    limit: int,
    cursor: str | None,
    action: str | None,
    target_type: str | None,
    actor_id: int | None,
) -> AuditPage:
    codec = CursorCodec(
        settings.JWT_SECRET,
        operation="auditList",
        filters={"action": action, "target_type": target_type, "actor_id": actor_id},
    )
    before = codec.decode(cursor) if cursor is not None else None
    rows = await AuditRepository(connection).list_page(
        limit=limit + 1,
        before=before,
        action=action,
        target_type=target_type,
        actor_id=actor_id,
    )
    page = rows[:limit]
    return AuditPage(
        items=[
            AuditEvent(
                id=str(row.id),
                actor_id=str(row.actor_id) if row.actor_id is not None else None,
                action=row.action,
                target_type=row.target_type,
                target_id=str(row.target_id),
                occurred_at=row.occurred_at,
                request_id=row.request_id,
            )
            for row in page
        ],
        next_cursor=codec.encode(page[-1].occurred_at, page[-1].id) if len(rows) > limit else None,
    )


async def change_role(
    connection: AsyncConnection, actor_id: int, target_id: int, new_role: UserRole
) -> Account:
    users = UsersRepository(connection)
    await users.lock_role_changes()
    # Recheck after waiting for the lock: a concurrent admin may have demoted the caller.
    actor = await users.lock_by_id(actor_id)
    if actor is None or not actor.is_active:
        raise AuthenticationError()
    if actor.role != UserRole.ADMIN:
        raise AuthorizationError()
    target = actor if actor_id == target_id else await users.lock_by_id(target_id)
    if target is None or target.phone_normalized is None:
        raise NotFoundError()
    if target.role == new_role:
        return target
    if target.is_active and target.role == UserRole.ADMIN and await users.active_admin_count() <= 1:
        raise ConflictError()
    return await users.change_role(target_id, new_role)
