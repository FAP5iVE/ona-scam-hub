from fastapi import APIRouter, Response

from app.api.deps import AppSettings, Transaction
from app.api.response_docs import responses_for
from app.schemas.identifiers import IdentifierInput, Lookup
from app.services.lookup_service import lookup_identifier

router = APIRouter()


@router.post(
    "/lookup",
    operation_id="lookup",
    responses=responses_for(200, 422, 429, no_store=True),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "lookup"},
)
async def lookup(
    request_body: IdentifierInput,
    response: Response,
    connection: Transaction,
    settings: AppSettings,
) -> Lookup:
    response.headers["Cache-Control"] = "no-store"
    return await lookup_identifier(connection, request_body.normalized, settings)
