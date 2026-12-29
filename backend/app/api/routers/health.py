import logging

from fastapi import APIRouter

from app.schemas.health import Health

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/health",
    operation_id="health",
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "none"},
    responses={
        200: {
            "headers": {
                "X-Request-ID": {"required": True, "schema": {"type": "string", "minLength": 1}}
            }
        }
    },
)
async def health() -> Health:
    logger.info("health_checked")
    return Health(status="ok")
