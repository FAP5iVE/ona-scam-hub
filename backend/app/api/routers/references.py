from fastapi import APIRouter

from app.api.deps import Transaction
from app.api.response_docs import responses_for
from app.schemas.references import BrandList, TagKind, TagList
from app.services import references

router = APIRouter()


@router.get(
    "/tags",
    operation_id="listTags",
    responses=responses_for(200, 422, 429),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "reads"},
)
async def list_tags(connection: Transaction, kind: TagKind | None = None) -> TagList:
    return await references.list_tags(connection, kind)


@router.get(
    "/brands",
    operation_id="listBrands",
    responses=responses_for(200, 429),
    openapi_extra={"x-roles": ["public"], "x-rate-limit-group": "reads"},
)
async def list_brands(connection: Transaction) -> BrandList:
    return await references.list_brands(connection)
