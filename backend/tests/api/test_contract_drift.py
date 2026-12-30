import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings", "isolated_logging")
_CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"
_CONTRACT = json.loads((_CONTRACTS / "openapi.v1.yaml").read_text())
_PREFIX = "/api/v1"

# Remove an operation from this set when the owning card registers its route.
_PENDING_OPERATIONS = {
    "analyticsSummary",
    "auditList",
    "changeRole",
    "claimQueue",
    "createAppeal",
    "createMerchant",
    "createReport",
    "createReview",
    "decideAppeal",
    "decideMerchantVerification",
    "decideReport",
    "decideReview",
    "listReviews",
    "lockIdentifier",
    "lookup",
    "myAppeals",
    "myMerchant",
    "myReports",
    "queueCounts",
    "readEvidence",
    "readMerchant",
    "recentFlags",
    "releaseQueue",
    "replyReview",
    "requestMerchantOtp",
    "retractReport",
    "startAppeal",
    "submitMerchantVerification",
    "unlockIdentifier",
    "updateMerchant",
    "verifyMerchantPhone",
    "withdrawAppeal",
}
_ENDPOINTS = {
    (path, method): operation
    for path, methods in _CONTRACT["paths"].items()
    for method, operation in methods.items()
}
_IMPLEMENTED = [
    (path, method, spec)
    for (path, method), spec in _ENDPOINTS.items()
    if spec["operationId"] not in _PENDING_OPERATIONS
]


@pytest.fixture
def generated() -> dict[str, Any]:
    return create_app().openapi()


def _schema(response: dict[str, Any]) -> dict[str, Any]:
    return response.get("content", {}).get("application/json", {}).get("schema", {})


def _fields(schema: dict[str, Any], document: dict[str, Any], prefix: str = "") -> set[str]:
    if "$ref" in schema:
        ref = schema["$ref"].removeprefix("#/components/schemas/")
        return _fields(document["components"]["schemas"][ref], document, prefix)
    fields: set[str] = set()
    for name, field in schema.get("properties", {}).items():
        address = f"{prefix}.{name}" if prefix else name
        fields.add(address)
        fields.update(_fields(field, document, address))
    if isinstance(schema.get("items"), dict):
        fields.update(_fields(schema["items"], document, f"{prefix}[]"))
    for composition in ("allOf", "anyOf", "oneOf"):
        for variant in schema.get(composition, []):
            fields.update(_fields(variant, document, prefix))
    return fields


def _validate(body: Any, schema: dict[str, Any], document: dict[str, Any]) -> None:
    if schema:
        Draft202012Validator({"components": document["components"], **schema}).validate(body)
    else:
        assert body is None, "A body was supplied for an operation with no JSON response"


def test_no_uncontracted_routes_or_methods(generated: dict[str, Any]) -> None:
    assert all(path.startswith(f"{_PREFIX}/") for path in generated["paths"])
    actual = {
        (path.removeprefix(_PREFIX), method)
        for path, methods in generated["paths"].items()
        for method in methods
    }
    assert actual <= _ENDPOINTS.keys()
    assert _PENDING_OPERATIONS <= {operation["operationId"] for operation in _ENDPOINTS.values()}


@pytest.mark.parametrize(
    ("path", "method", "expected"),
    [
        pytest.param(path, method, spec, id=spec["operationId"])
        for path, method, spec in _IMPLEMENTED
    ],
)
def test_implemented_responses_match_contract(
    generated: dict[str, Any], path: str, method: str, expected: dict[str, Any]
) -> None:
    generated_operation = generated["paths"][_PREFIX + path][method]
    operation_id = expected["operationId"]
    assert generated_operation["operationId"] == operation_id
    responses = generated_operation["responses"]
    assert set(responses) == set(expected["responses"])
    for status, response in expected["responses"].items():
        pinned, documented = _schema(response), _schema(responses[status])
        assert bool(pinned) == bool(documented), (operation_id, status)
        assert _fields(pinned, _CONTRACT) == _fields(documented, generated), (operation_id, status)


@pytest.mark.parametrize(
    ("path", "method"),
    [
        pytest.param(
            path,
            method,
            id=spec["operationId"],
            marks=pytest.mark.xfail(
                strict=True, raises=KeyError, reason="Implementation belongs to a later card"
            ),
        )
        for (path, method), spec in _ENDPOINTS.items()
        if spec["operationId"] in _PENDING_OPERATIONS
    ],
)
def test_pending_route_is_installed(generated: dict[str, Any], path: str, method: str) -> None:
    assert generated["paths"][_PREFIX + path][method]


@pytest.mark.parametrize(
    ("path", "method", "expected"),
    [
        pytest.param(path, method, spec, id=spec["operationId"])
        for path, method, spec in _IMPLEMENTED
    ],
)
def test_success_fixtures_validate_against_implemented_response_models(
    generated: dict[str, Any], path: str, method: str, expected: dict[str, Any]
) -> None:
    operation_id = expected["operationId"]
    responses = generated["paths"][_PREFIX + path][method]["responses"]
    successes = []
    for fixture_path in sorted((_CONTRACTS / "fixtures" / operation_id).glob("*.json")):
        fixture = json.loads(fixture_path.read_text())
        status = fixture["status"]
        if not 200 <= status < 300:
            continue
        successes.append(fixture_path.name)
        body = fixture["body"]
        _validate(body, _schema(expected["responses"][str(status)]), _CONTRACT)
        if operation_id == "health" and fixture_path.name == "success.json":
            # The contract retains BP-01's startup shape for the old mock fixture.
            _validate(body, {"$ref": "#/components/schemas/HealthStartup"}, _CONTRACT)
        else:
            _validate(body, _schema(responses[str(status)]), generated)
    assert successes, operation_id
