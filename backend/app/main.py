import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.exceptions import ExceptionMiddleware

from app.api.error_handlers import (
    domain_error,
    method_not_allowed,
    request_validation_error,
    route_not_found,
    unexpected_error,
)
from app.api.routers import api_router
from app.config import Settings
from app.db.database import Database
from app.exceptions import DomainError
from app.logging_config import configure_logging
from app.middleware.rate_limit import enforce_rate_limit, maintain_rate_limits
from app.middleware.request_id import RequestIDMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    configure_logging(settings.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        database = Database(settings)
        # Keep liveness available while the pool retries a cold or unavailable database.
        await database.open(wait=False)
        application.state.database = database
        cleanup = asyncio.create_task(maintain_rate_limits(database))
        try:
            yield
        finally:
            application.state.database = None
            cleanup.cancel()
            try:
                with suppress(asyncio.CancelledError):
                    await cleanup
            finally:
                await database.close()

    app = FastAPI(title="Ona Scam Hub API", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.database = None
    app.include_router(api_router, prefix="/api/v1", dependencies=[Depends(enforce_rate_limit)])

    app.add_exception_handler(DomainError, domain_error)
    app.add_exception_handler(RequestValidationError, request_validation_error)
    app.add_exception_handler(404, route_not_found)
    app.add_exception_handler(405, method_not_allowed)
    # Render unexpected route failures before the outer CORS and request ID middleware finish.
    app.add_middleware(ExceptionMiddleware, handlers={Exception: unexpected_error})
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(RequestIDMiddleware, settings=settings)
    return app
