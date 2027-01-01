"""Capture one supported response for every real contract operation."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
from dbtool import DbtoolError
from local_checks import no_database_env
from qa03 import (
    ROOT,
    JourneyError,
    available_port,
    real_backend,
    seeded_database,
    test_environment,
)

CONTRACTS = ROOT / "contracts"
NOTE = "Synthetic round trip"
PASSWORD = "ona-synthetic-demo-only"


def phone(suffix: int) -> str:
    return f"+265000000{suffix:03d}"


class Capture:
    def __init__(self, origin: str, console: Path):
        contract = json.loads((CONTRACTS / "openapi.v1.yaml").read_text())
        self.operations = {
            operation["operationId"]: (method, path)
            for path, methods in contract["paths"].items()
            for method, operation in methods.items()
        }
        self.console = console
        self.http = httpx.Client(base_url=origin + "/api/v1", trust_env=False)
        self.rows = {}

    def call(
        self,
        operation: str,
        *,
        token: str = "",
        body=None,
        params=None,
        case="success",
        **parameters,
    ):
        method, path = self.operations[operation]
        for name, value in parameters.items():
            path = path.replace("{" + name + "}", str(value))
        fixture = json.loads(
            (CONTRACTS / "fixtures" / operation / f"{case}.json").read_text()
        )
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = self.http.request(
            method, path.lstrip("/"), headers=headers, json=body, params=params
        )
        if response.status_code != fixture["status"]:
            raise JourneyError(
                f"{operation}/{case} returned HTTP {response.status_code}, expected {fixture['status']}."
            )
        try:
            received = response.json() if response.content else None
        except ValueError:
            raise JourneyError(f"{operation}/{case} returned invalid JSON.") from None
        if response.status_code == 204 and response.content:
            raise JourneyError(f"{operation}/{case} returned a body with HTTP 204.")
        captured = received
        if isinstance(received, dict):
            captured = {
                key: (
                    "synthetic session token"
                    if isinstance(value, str) and value
                    else value
                )
                if key in {"access_token", "refresh_token"}
                else value
                for key, value in received.items()
            }
        request_id = response.headers.get("X-Request-ID")
        self.rows[operation, case] = {
            "operationId": operation,
            "case": case,
            "status": response.status_code,
            "body": captured,
            "requestId": request_id,
        }
        return received

    def otp(self, operation: str, **kwargs) -> str:
        offset = self.console.stat().st_size
        self.call(operation, **kwargs)
        for _ in range(50):
            with self.console.open("rb") as stream:
                stream.seek(offset)
                result = re.search(
                    rb'"event":\s*"synthetic_registration_otp",\s*"code":\s*"([0-9]{6})"',
                    stream.read(),
                )
            if result:
                return result[1].decode()
            time.sleep(0.1)
        raise JourneyError(f"{operation} did not deliver a synthetic console code.")

    def save(self, output: Path) -> None:
        missing = self.operations.keys() - {operation for operation, _ in self.rows}
        if missing:
            raise JourneyError(
                "Missing real responses for " + ", ".join(sorted(missing))
            )
        output.write_text(json.dumps(list(self.rows.values())), encoding="utf-8")
        sys.stdout.write(
            f"Captured {len(self.rows)} responses across {len(self.operations)} operations.\n"
        )


def authentication(api: Capture):
    phone_number = phone(190)
    session = api.call("register", body={"phone": phone_number, "password": PASSWORD})
    token = session["access_token"]
    code = api.otp("requestOtp", body={"phone": phone_number})
    user = api.call("verifyOtp", token=token, body={"code": code})
    signed_in = api.call("login", body={"phone": phone_number, "password": PASSWORD})
    rotated = api.call("refresh", body={"refresh_token": signed_in["refresh_token"]})
    api.call("me", token=rotated["access_token"])
    api.call("logout", body={"refresh_token": rotated["refresh_token"]})
    return user


def claims(api: Capture, staff: str, kind: str, case: str, operation: str) -> None:
    claim = api.call("claimQueue", token=staff, body={"kind": kind}, case=case)
    api.call(
        operation,
        token=staff,
        id=claim["id"],
        body={
            "decision": "accept",
            "note": NOTE,
            "claim_token": claim["claim_token"],
        },
    )


def run_scenarios(api: Capture) -> None:
    api.call("health", case="database_ready")
    api.call("ready")
    for suffix, case in (
        (201, "unknown"),
        (202, "pending_review"),
        (204, "high_risk"),
        (213, "under_appeal"),
    ):
        api.call("lookup", body={"type": "phone", "value": phone(suffix)}, case=case)
    api.call("recentFlags")
    scam_tag = api.call("listTags", params={"kind": "scam"})["items"][0]["id"]
    review_tag = api.call("listTags", params={"kind": "review"})["items"][0]["id"]
    api.call("listBrands")
    created_user = authentication(api)

    def login(suffix: int):
        return api.call("login", body={"phone": phone(suffix), "password": PASSWORD})[
            "access_token"
        ]

    reporter, owner, staff, admin = (login(suffix) for suffix in (116, 106, 128, 130))
    api.call(
        "changeRole", token=admin, id=created_user["id"], body={"role": "merchant"}
    )
    merchant = login(190)
    report = api.call(
        "createReport",
        token=reporter,
        body={
            "identifier": {"type": "phone", "value": phone(291)},
            "tag_ids": [scam_tag],
            "channel": "sms",
        },
    )
    api.call("myReports", token=reporter)
    api.call("retractReport", token=reporter, id=report["id"])
    api.call("queueCounts", token=staff)
    claim = api.call("claimQueue", token=staff, body={"kind": "report"})
    api.call(
        "releaseQueue",
        token=staff,
        body={key: claim[key] for key in ("id", "kind", "claim_token")},
    )
    claims(api, staff, "report", "success", "decideReport")
    target = claim["details"]["identifier_id"]
    api.call("lockIdentifier", token=staff, id=target, body={"note": NOTE})
    api.call("unlockIdentifier", token=staff, id=target, body={"note": NOTE})
    api.call("readEvidence", token=staff, id="1", case="not_found")

    claims(api, staff, "appeal", "success_appeal", "decideAppeal")
    appeal_input = {"identifier": {"type": "phone", "value": phone(205)}}
    code = api.otp("startAppeal", token=reporter, body=appeal_input)
    appeal = api.call(
        "createAppeal",
        token=reporter,
        body=appeal_input | {"code": code, "reason": NOTE},
    )
    api.call("myAppeals", token=reporter)
    api.call("withdrawAppeal", token=reporter, id=appeal["id"])
    api.call("claimQueue", token=staff, body={"kind": "appeal"}, case="empty")

    api.call(
        "createMerchant",
        token=merchant,
        body={"slug": "round-trip", "name": "Synthetic Shop", "description": NOTE},
    )
    api.call("myMerchant", token=merchant)
    api.call("updateMerchant", token=merchant, body={"name": "Synthetic Round Trip"})
    code = api.otp("requestMerchantOtp", token=merchant, body={"phone": phone(293)})
    api.call("verifyMerchantPhone", token=merchant, body={"code": code})
    api.call("submitMerchantVerification", token=merchant, body={"note": NOTE})
    claims(
        api,
        staff,
        "merchant_verification",
        "success_merchant_verification",
        "decideMerchantVerification",
    )
    api.call("readMerchant", slug="synthetic-shop-6")
    review = api.call(
        "createReview",
        token=reporter,
        slug="synthetic-shop-6",
        body={
            "rating": 5,
            "tag_ids": [review_tag],
            "comment": NOTE,
        },
    )
    claims(api, staff, "review_comment", "success_review_comment", "decideReview")
    api.call("replyReview", token=owner, id=review["id"], body={"text": NOTE})
    api.call("listReviews", slug="synthetic-shop-6")
    api.call("analyticsSummary", token=admin)
    api.call(
        "auditList", token=admin, params={"actor_id": api.call("me", token=admin)["id"]}
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scratch-db",
        required=True,
        help="unused database matching local TEST_DATABASE_URL",
    )
    opts = parser.parse_args()
    try:
        env = test_environment(opts.scratch_db)
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if npm is None:
            raise JourneyError("npm is required for the checked-in Zod validators.")
        port = available_port()
        with TemporaryDirectory(prefix="ona-qa04-") as workspace:
            console = Path(workspace) / "otp.log"
            output = Path(workspace) / "response.json"
            with seeded_database(env), real_backend(env, console, port):
                capture = Capture(f"http://127.0.0.1:{port}", console)
                with capture.http:
                    run_scenarios(capture)
                    capture.save(output)
            validation_env = no_database_env(dict(os.environ))
            for key in ("IDENTIFIER_HMAC_KEY", "JWT_SECRET", "PROXY_SHARED_SECRET"):
                validation_env.pop(key, None)
            check = subprocess.run(
                [
                    npm,
                    "exec",
                    "--offline",
                    "--",
                    "vitest",
                    "run",
                    "tests/contract.test.ts",
                ],
                cwd=ROOT / "frontend",
                env=validation_env | {"ONA_QA04_CAPTURE": str(output)},
                check=False,
            )
            return check.returncode
    except (DbtoolError, JourneyError) as error:
        sys.stderr.write(f"QA-04: {error}\n")
    except (OSError, httpx.HTTPError, KeyError, TypeError, ValueError):
        sys.stderr.write(
            "QA-04: local HTTP capture or scenario data was unavailable.\n"
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
