from fastapi import APIRouter

from app.api.routers import (
    admin,
    appeals,
    auth,
    feed,
    health,
    lookup,
    merchants,
    moderation,
    references,
    reports,
    reviews,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(references.router)
api_router.include_router(lookup.router)
api_router.include_router(reports.router)
api_router.include_router(feed.router)
api_router.include_router(admin.router)
api_router.include_router(merchants.router)
api_router.include_router(moderation.router)
api_router.include_router(appeals.router)
api_router.include_router(merchants.verification_router)
api_router.include_router(reviews.router)
