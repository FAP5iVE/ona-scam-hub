"""Check that OpenAPI and mock fixtures cover the documented operations."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OPERATION_ROW = re.compile(
    r"^\| (\w+) \| (GET|POST|PATCH|PUT|DELETE) `([^`]+)` \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$",
    re.MULTILINE,
)
ROLE_NAMES = {"R": "reporter", "M": "merchant", "S": "moderator", "A": "admin", "public": "public"}
GLOBAL_ERRORS = {"internal_error", "unavailable"}
ERROR_ROW = re.compile(r"^\| ([45][0-9]{2}) \| (.+) \|$", re.MULTILINE)


def error_code(body: object, request_id: str) -> str | None:
    if not isinstance(body, dict) or set(body) != {"error"} or not isinstance(body["error"], dict):
        return None
    error = body["error"]
    fields = {"code", "message", "request_id"}
    if not fields <= error.keys() or error.keys() - fields - {"details"}:
        return None
    if not all(isinstance(error[field], str) and error[field] for field in fields):
        return None
    details = error.get("details", {})
    if error["request_id"] != request_id or not isinstance(details, dict) or details.keys() - {"field", "reason"}:
        return None
    return error["code"] if all(isinstance(value, str) for value in details.values()) else None


def coverage(root: Path, schema: dict) -> list[str]:
    spec = (root / "docs/spec/07-API-CONTRACT.md").read_text(encoding="utf-8")
    error_statuses = {
        code: int(status)
        for status, codes in ERROR_ROW.findall(spec)
        for code in re.findall(r"`(\w+)`", codes)
    }
    documented = set()
    failures = []
    for name, verb, path, access, success, errors in OPERATION_ROW.findall(spec):
        documented.add((path, verb.lower()))
        operation = schema.get("paths", {}).get(path, {}).get(verb.lower())
        if not operation:
            failures.append(f"Missing OpenAPI operation: {verb} {path}")
            continue
        roles_text, group = map(str.strip, access.split("/"))
        roles = [ROLE_NAMES[role.strip()] for role in roles_text.split(",")]
        if (operation.get("operationId"), operation.get("x-roles"), operation.get("x-rate-limit-group")) != (name, roles, group):
            failures.append(f"Operation ID, roles or rate group differs: {name}")

        successes = {int(code) for code in re.findall(r"\b2[0-9]{2}\b", success)}
        expected_errors = GLOBAL_ERRORS | set(re.findall(r"`(\w+)`", errors))
        if roles != ["public"]:
            expected_errors |= {"auth_invalid", "forbidden"}
        if verb != "GET" or "{" in path or name in {"listTags", "recentFlags", "myReports", "myAppeals", "listReviews", "auditList"}:
            expected_errors.add("validation_error")
        seen_successes = set()
        seen_errors = set()
        responses = operation.get("responses", {})
        for fixture in sorted((root / "contracts/fixtures" / name).glob("*.json")):
            payload = json.loads(fixture.read_text(encoding="utf-8"))
            status = payload.get("status")
            if not isinstance(status, int) or str(status) not in responses:
                failures.append(f"Fixture has undocumented status: {name}/{fixture.name}")
                continue
            headers = payload.get("headers", {})
            request_id = headers.get("X-Request-ID")
            if not isinstance(request_id, str) or not request_id:
                failures.append(f"Fixture lacks X-Request-ID: {name}/{fixture.name}")
                continue
            body = payload.get("body")
            if 200 <= status < 300:
                if status not in successes:
                    failures.append(f"Fixture has unexpected success status: {name}/{fixture.name}")
                elif (status == 204) != (body is None):
                    failures.append(f"Fixture body does not match its status: {name}/{fixture.name}")
                seen_successes.add(status)
            else:
                code = error_code(body, request_id)
                if code is None:
                    failures.append(f"Fixture lacks a valid error envelope: {name}/{fixture.name}")
                    continue
                if code not in expected_errors or error_statuses.get(code) != status:
                    failures.append(f"Fixture error code and status differ: {name}/{fixture.name}")
                    continue
                seen_errors.add(code)
                if status == 429 and not str(headers.get("Retry-After", "")).isdecimal():
                    failures.append(f"429 fixture lacks Retry-After: {name}/{fixture.name}")
        for item in sorted(successes - seen_successes):
            failures.append(f"Missing success fixture: {name} {item}")
        for item in sorted(expected_errors - seen_errors):
            failures.append(f"Missing error fixture: {name} {item}")

    implemented = {(path, verb) for path, route in schema.get("paths", {}).items()
                   for verb in route if verb.upper() in {"GET", "POST", "PATCH", "PUT", "DELETE"}}
    for path, verb in sorted(implemented - documented):
        failures.append(f"Undocumented OpenAPI operation: {verb.upper()} {path}")
    if not documented:
        failures.append("No operations found in the Markdown contract.")
    return failures


def main() -> int:
    openapi = ROOT / "contracts/openapi.v1.yaml"
    if not openapi.is_file():
        sys.stderr.write("Contract coverage is blocked: contracts/openapi.v1.yaml is missing.\n")
        return 1
    try:
        import yaml
        from openapi_spec_validator import validate
        from openapi_spec_validator.validation.exceptions import OpenAPIValidationError
    except ImportError:
        sys.stderr.write("Install the approved OpenAPI validation dependencies before running coverage.\n")
        return 1
    try:
        schema = yaml.safe_load(openapi.read_text(encoding="utf-8"))
        validate(schema)
        failures = coverage(ROOT, schema)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, yaml.YAMLError, OpenAPIValidationError):
        sys.stderr.write("Could not validate the OpenAPI document or fixture files.\n")
        return 1
    if failures:
        sys.stderr.write("\n".join(failures) + "\n")
        return 1
    sys.stdout.write("PASS: documented operations have OpenAPI definitions and fixtures.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
