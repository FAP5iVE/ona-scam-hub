import json
import tempfile
import unittest
from pathlib import Path

from scripts.contract_coverage import coverage


class ContractCoverageTests(unittest.TestCase):
    def test_operation_requires_fixture_statuses_and_approved_access(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        root = Path(fixture.name)
        spec = root / "docs/spec/07-API-CONTRACT.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(
            "| 500 | `internal_error` |\n| 503 | `unavailable` |\n"
            "| health | GET `/health` | public / none | 200 Health | — |\n",
            encoding="utf-8",
        )
        operation = {
            "operationId": "health", "x-roles": ["public"], "x-rate-limit-group": "none",
            "responses": dict.fromkeys(("200", "500", "503"), {}),
        }
        contract = {"paths": {"/health": {"get": operation}}}
        self.assertIn("Missing success fixture: health 200", coverage(root, contract))
        cases = root / "contracts/fixtures/health"
        cases.mkdir(parents=True)
        def write_case(name, status):
            body = {"status": "ok"} if status == 200 else {"error": {
                "code": name, "message": "Service unavailable", "request_id": "fixture-request",
            }}
            payload = {"status": status, "headers": {"X-Request-ID": "fixture-request"}, "body": body}
            (cases / f"{name}.json").write_text(json.dumps(payload), encoding="utf-8")

        write_case("ok", 200)
        write_case("internal_error", 500)
        write_case("unavailable", 503)
        self.assertEqual(coverage(root, contract), [])
        operation["x-roles"] = ["admin"]
        self.assertIn("Operation ID, roles or rate group differs: health", coverage(root, contract))
        write_case("unavailable", 500)
        self.assertIn("Fixture error code and status differ: health/unavailable.json", coverage(root, contract))


if __name__ == "__main__":
    unittest.main()
