"""Measure bounded lookup latency and the limiter on a local synthetic API."""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics
import sys
from time import monotonic
from urllib.parse import urlsplit

import httpx


def local_origin(value: str) -> str:
    try:
        url = urlsplit(value)
        if (
            url.scheme != "http"
            or url.hostname not in {"127.0.0.1", "::1"}
            or url.port is None
            or url.username is not None
            or url.password is not None
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
        ):
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(
            "use a literal loopback HTTP origin and port"
        ) from None
    return value.rstrip("/")


async def measure(origin: str, count: int, rate: float) -> dict:
    successes = []
    denied = 0
    first_limited = None
    start = monotonic()
    async with httpx.AsyncClient(
        base_url=origin,
        timeout=5,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        for index in range(count):
            await asyncio.sleep(max(0, start + index / rate - monotonic()))
            sent = monotonic()
            response = await client.post(
                "/api/v1/lookup",
                json={
                    "type": "website",
                    "value": "bulk-10000.scale.example.test",
                },
            )
            elapsed_ms = (monotonic() - sent) * 1_000
            if response.status_code == 200:
                successes.append(elapsed_ms)
            elif response.status_code == 429:
                denied += 1
                if first_limited is None:
                    delay = response.headers.get("Retry-After", "")
                    if not delay.isascii() or not delay.isdigit() or int(delay) <= 0:
                        raise ValueError("missing positive Retry-After")
                    first_limited = {
                        "request": index + 1,
                        "retry_after_seconds": int(delay),
                    }
            else:
                raise ValueError(f"unexpected HTTP {response.status_code}")
    if not successes:
        raise ValueError("no successful response samples")
    successful = sorted(successes)
    return {
        "requests": count,
        "planned_requests_per_second": rate,
        "successful": len(successes),
        "limited": denied,
        "first_limited": first_limited,
        "p50_ms": round(statistics.median(successes), 3),
        "p95_ms": round(successful[math.ceil(len(successful) * 0.95) - 1], 3),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", type=local_origin, required=True)
    parser.add_argument("--count", type=int, default=24)
    parser.add_argument("--rate", type=float, default=4)
    options = parser.parse_args()
    if not 1 <= options.count <= 60 or not 0.5 <= options.rate <= 5:
        parser.error("use 1–60 requests at 0.5–5 requests per second")
    try:
        report = asyncio.run(measure(options.origin, options.count, options.rate))
    except httpx.HTTPError:
        sys.stderr.write("Local lookup endpoint was unavailable.\n")
        return 1
    except ValueError as error:
        sys.stderr.write(f"Lookup evidence incomplete ({error}).\n")
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
