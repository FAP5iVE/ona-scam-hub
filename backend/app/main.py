import logging
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response

from app.config import Settings
from app.logging_config import configure_logging, request_id
from app.schemas.health import Health

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    configure_logging(settings.LOG_LEVEL)
    app = FastAPI(title="Ona Scam Hub API", version="1.0.0")
    app.state.settings = settings

    @app.middleware("http")
    async def correlate_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        correlation = str(uuid4())
        previous = request_id.set(correlation)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = correlation
            return response
        finally:
            request_id.reset(previous)

    @app.get(
        "/api/v1/health",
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

    return app
