import pytest
from pydantic import ValidationError

from app.schemas.merchants import Merchant, MerchantCreate, MerchantSelf, MerchantUpdate


@pytest.mark.parametrize(
    "slug", ["me", "ab", "-shop", "shop-", "shop--name", "Shop-name", "a" * 49, "a_b"]
)
def test_invalid_slug_rejected(slug: str) -> None:
    with pytest.raises(ValidationError):
        MerchantCreate(slug=slug, name="Synthetic shop")


@pytest.mark.parametrize(
    "patch",
    [
        {},
        {"name": " "},
        {"slug": "me"},
        {"description": None},
        {"description": "a" * 501},
        {"phone": "+265000000901"},
    ],
)
def test_invalid_patch_rejected(patch: dict) -> None:
    with pytest.raises(ValidationError):
        MerchantUpdate.model_validate(patch)


def test_merchant_schema_is_strict_and_omits_private_fields() -> None:
    minimal = {
        "slug": "synthetic-shop",
        "name": "Synthetic shop",
        "badge": "none",
        "rating_summary": {"review_count": 0, "average_rating": None},
    }
    assert Merchant.model_validate(minimal).model_dump(mode="json") == minimal
    with pytest.raises(ValidationError):
        Merchant.model_validate({**minimal, "phone": "+265000000901"})
    with pytest.raises(ValidationError):
        Merchant.model_validate({**minimal, "phone_status": "DELISTED"})
    with pytest.raises(ValidationError):
        Merchant.model_validate({**minimal, "verification_status": "unverified"})
    assert MerchantUpdate.model_validate({"description": ""}).model_dump() == {"description": ""}


def test_private_merchant_schema_requires_verification_and_omits_public_rating() -> None:
    minimal = {
        "slug": "synthetic-shop",
        "name": "Synthetic shop",
        "badge": "none",
        "verification_status": "unverified",
    }
    assert MerchantSelf.model_validate(minimal).model_dump(mode="json") == minimal
    with pytest.raises(ValidationError):
        MerchantSelf.model_validate({**minimal, "phone": "+265000000901"})
    with pytest.raises(ValidationError):
        MerchantSelf.model_validate(
            {**minimal, "rating_summary": {"review_count": 0, "average_rating": None}}
        )
