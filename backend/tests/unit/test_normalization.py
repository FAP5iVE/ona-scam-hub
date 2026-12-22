import json
from pathlib import Path

import pytest

from app.domain.enums import IdentifierType
from app.domain.normalization import normalize
from app.exceptions import ValidationDomainError

CASES = Path(__file__).resolve().parents[3] / "shared" / "normalization-cases.json"


def _assert_rejected(kind: str, raw: str, reason: str) -> None:
    with pytest.raises(ValidationDomainError) as caught:
        normalize(kind, raw)
    assert caught.value.code == "validation_error"
    assert caught.value.details == {"reason": reason}
    assert not raw or raw not in str(caught.value)


@pytest.mark.parametrize("case", json.loads(CASES.read_text(encoding="utf-8")))
def test_shared_contract(case: dict[str, str]) -> None:
    kind = case["type"]
    if "error" in case:
        _assert_rejected(kind, case["input"], case["error"])
    else:
        identifier = normalize(kind, case["input"])
        assert identifier.type is IdentifierType(kind)
        assert identifier.normalized_value == case["expected"]
        assert identifier.normalized_value not in repr(identifier)
        assert normalize(kind, identifier.normalized_value) == identifier


@pytest.mark.parametrize(
    ("kind", "raw", "expected"),
    [
        ("phone", "+265 ０００ ０００ ０１２", "+265000000012"),
        ("phone", "0(000)000-013", "+265000000013"),
        ("website", "HtTpS://Demo.EXAMPLE.Test.:443/a?utm_campaign=test#end", "demo.example.test"),
        ("website", "example.test:65535", "example.test"),
        ("website", "https://example.test/" + "x" * 491, "example.test"),
        ("social", "X:@" + "A" * 64, "x:" + "a" * 64),
        ("email", "A+b.C@Example.Test.", "a+b.c@example.test"),
        ("email", "a" * 64 + "@example.test", "a" * 64 + "@example.test"),
    ],
)
def test_boundary_values(kind: str, raw: str, expected: str) -> None:
    assert normalize(kind, raw).normalized_value == expected


@pytest.mark.parametrize(
    ("kind", "raw"),
    [
        ("phone", "+265 ()000000014"),
        ("phone", "+265 )000(000014"),
        ("phone", "+265 000000014\n"),
        ("phone", "+265 000000014+"),
        ("phone", "0" * 12),
        ("email", "a" * 65 + "@example.test"),
        ("email", "a.@example.test"),
        ("email", "a@exa_mple.test"),
        ("email", "a@example.test.."),
        ("social", "whatsapp:0000000001"),
        ("social", "facebook:" + "A" * 65),
        ("social", "x:K"),
        ("website", "https://example.test/" + "x" * 492),
        ("website", "https://example.test/\x00"),
        ("website", "example.test:"),
        ("website", "example.test:0"),
        ("website", "https://example.test:8a"),
        ("website", "K.example.test"),
        ("website", "example.123"),
        ("website", "example.x"),
        ("website", "a" * 64 + ".example.test"),
        ("website", "example.test/path"),
        ("website", "https://example.test\\other"),
        ("website", "   "),
    ],
)
def test_invalid_identifiers_have_stable_reasons(kind: str, raw: str) -> None:
    _assert_rejected(kind, raw, f"invalid_{kind}")


def test_unknown_type_never_appears_in_the_error() -> None:
    _assert_rejected("unknown_input", "fixture", "invalid_type")
