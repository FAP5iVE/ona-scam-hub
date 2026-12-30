import json
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from app.exceptions import ValidationDomainError
from app.schemas.common import Id, PageLimit
from app.schemas.identifiers import FlagPage, IdentifierInput, Lookup, LookupLinks
from app.schemas.reports import Report, ReportCreate, ReportPage

_ROOT = Path(__file__).resolve().parents[3]
_SHARED_CASES = json.loads((_ROOT / "shared/normalization-cases.json").read_text(encoding="utf-8"))
_CASES = [
    *_SHARED_CASES,
    {"type": "social", "input": "  X:@Fixture.Mixed_9  ", "expected": "x:fixture.mixed_9"},
]
_LOOKUP = TypeAdapter(Lookup)
_FIXTURE_MODELS = {
    "lookup": _LOOKUP,
    "recentFlags": FlagPage,
    "createReport": Report,
    "myReports": ReportPage,
}


def _body(operation: str, case: str = "success") -> dict:
    fixture = _ROOT / "contracts" / "fixtures" / operation / f"{case}.json"
    return json.loads(fixture.read_text(encoding="utf-8"))["body"]


def test_each_identifier_type_has_at_least_fifteen_parity_cases() -> None:
    counts = Counter(case["type"] for case in _CASES)
    assert set(counts) == {"phone", "email", "social", "website"}
    assert all(count >= 15 for count in counts.values())


@pytest.mark.parametrize("case", _CASES)
def test_identifier_schema_uses_shared_normalization(case: dict[str, str]) -> None:
    request = {"type": case["type"], "value": case["input"]}
    if "error" in case:
        with pytest.raises(ValidationDomainError) as error:
            IdentifierInput.model_validate(request)
        assert error.value.details == {"reason": case["error"]}
    else:
        parsed = IdentifierInput.model_validate(request)
        assert parsed.normalized.normalized_value == case["expected"]
        assert parsed.normalized.type == case["type"]
        assert parsed.model_dump() == request
        assert "value=" not in repr(parsed)


@pytest.mark.parametrize(
    "rejected",
    [{"type": "unknown"}, {"value": 123}, {"value": " "}, {"value": "x" * 513}, {"extra": "field"}],
)
def test_identifier_shape_rejects_uncontracted_input(rejected: dict) -> None:
    request = {"type": "website", "value": "synthetic.example.test", **rejected}
    with pytest.raises(ValidationError):
        IdentifierInput.model_validate(request)


@pytest.mark.parametrize(
    ("operation", "case"),
    [
        ("lookup", "success"),
        ("lookup", "unknown"),
        ("lookup", "pending_review"),
        ("lookup", "under_appeal"),
        ("lookup", "high_risk"),
        ("recentFlags", "success"),
        ("createReport", "success"),
        ("myReports", "success"),
    ],
)
def test_success_fixtures_round_trip_through_the_strict_response_models(
    operation: str, case: str
) -> None:
    body = _body(operation, case)
    target = _FIXTURE_MODELS[operation]
    value = (
        target.validate_json(json.dumps(body))
        if isinstance(target, TypeAdapter)
        else target.model_validate_json(json.dumps(body))
    )
    assert value.model_dump(mode="json") == body


@pytest.mark.parametrize("case", ["unknown", "pending_review", "under_appeal"])
@pytest.mark.parametrize("metadata", ["report_count", "tags", "last_flagged_at"])
def test_non_high_risk_rejects_high_risk_metadata(case: str, metadata: str) -> None:
    body = _body("lookup", case)
    body[metadata] = _body("lookup", "high_risk")[metadata]
    with pytest.raises(ValidationError):
        _LOOKUP.validate_json(json.dumps(body))


@pytest.mark.parametrize(
    "private_field",
    ["normalized_value", "lookup_key", "identifier_id", "reporter_id", "description"],
)
def test_lookup_flag_and_report_reject_private_fields(private_field: str) -> None:
    fields = [(_LOOKUP, _body("lookup")), (Report, _body("createReport"))]
    for model, body in fields:
        body[private_field] = "synthetic private input"
        with pytest.raises(ValidationError):
            if isinstance(model, TypeAdapter):
                model.validate_json(json.dumps(body))
            else:
                model.model_validate_json(json.dumps(body))
    flags = _body("recentFlags")
    flags["items"][0][private_field] = "synthetic private input"
    with pytest.raises(ValidationError):
        FlagPage.model_validate_json(json.dumps(flags))


@pytest.mark.parametrize("case", ["//example.test", "/\\example.test", "/\t/example.test"])
def test_lookup_links_reject_external_destinations(case: str) -> None:
    with pytest.raises(ValidationError):
        LookupLinks(how_it_works=case)


def test_lookup_links_cannot_contain_identifier_input() -> None:
    with pytest.raises(ValidationError):
        LookupLinks(how_it_works="/how-it-works", appeal="/appeal?phone=+265000000019")


def test_lookup_metadata_is_required_for_high_risk_and_omitted_for_unknown() -> None:
    high_risk = _body("lookup", "high_risk")
    high_risk.pop("tags")
    with pytest.raises(ValidationError):
        _LOOKUP.validate_json(json.dumps(high_risk))
    unknown = _LOOKUP.validate_json(json.dumps(_body("lookup")))
    assert unknown.links.model_dump() == {"how_it_works": "/how-it-works"}
    assert "report_count" not in unknown.model_dump()


def _report_input() -> dict:
    return {
        "identifier": {"type": "social", "value": "x:@Fixture"},
        "tag_ids": ["1"],
        "channel": "social",
    }


def test_report_accepts_maximum_description_and_omits_absent_optional_fields() -> None:
    base = ReportCreate.model_validate(_report_input())
    assert set(base.model_dump()) == {"identifier", "tag_ids", "channel"}
    bounded = ReportCreate.model_validate(
        {**_report_input(), "brand_id": "2", "description": "é" * 1000}
    )
    assert bounded.model_dump()["brand_id"] == "2"
    assert len(bounded.model_dump()["description"]) == 1000
    assert "description=" not in repr(bounded)


@pytest.mark.parametrize(
    "rejected",
    [
        {"description": "a" * 1001},
        {"description": None},
        {"brand_id": None},
        {"brand_id": "9223372036854775808"},
        {"tag_ids": []},
        {"tag_ids": ["1", "1"]},
        {"tag_ids": [1]},
        {"tag_ids": ["01"]},
        {"channel": "unknown"},
        {"status": "accepted"},
    ],
)
def test_report_rejects_invalid_shape(rejected: dict) -> None:
    with pytest.raises(ValidationError):
        ReportCreate.model_validate({**_report_input(), **rejected})


def test_report_response_uses_utc_and_requires_an_already_masked_identifier() -> None:
    timestamp = datetime(2026, 12, 20, 11, tzinfo=timezone(timedelta(hours=2)))
    report = Report(id="1", status="accepted", masked_identifier="***", created_at=timestamp)
    assert report.created_at == datetime(2026, 12, 20, 9, tzinfo=UTC)
    assert report.model_dump(mode="json")["created_at"] == "2026-12-20T09:00:00Z"
    with pytest.raises(ValidationError):
        Report(
            id="1",
            status="accepted",
            masked_identifier="fixture.example.test",
            created_at=timestamp,
        )


def test_common_types_pin_id_and_page_limit_boundaries() -> None:
    ids = TypeAdapter(Id)
    limits = TypeAdapter(PageLimit)
    assert ids.validate_python("9223372036854775807") == "9223372036854775807"
    assert limits.validate_python(1) == 1
    assert limits.validate_python(50) == 50
    with pytest.raises(ValidationError):
        ids.validate_python("9223372036854775808")
    with pytest.raises(ValidationError):
        limits.validate_python(0)
    with pytest.raises(ValidationError):
        limits.validate_python(51)
