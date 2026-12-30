"""Verify two-connection report claiming and status updates on a seeded scratch database."""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlsplit

from psycopg import Connection, connect

from backend.tests.database_setup import scratch_url

ROOT = Path(__file__).resolve().parents[2]
CLAIM_RUNS = 20


def inserted_report(connection: Connection, target: int, reporter: int) -> None:
    connection.execute(
        """
        INSERT INTO public.reports (identifier_id, reporter_id, cycle, channel)
        SELECT id, %(reporter)s, cycle, 'call' FROM public.identifiers WHERE id = %(target)s
        """,
        {"target": target, "reporter": reporter},
    )


def count_reporters(connection: Connection, target: int) -> int:
    (count,) = connection.execute(
        "SELECT public.independent_reporter_count(%s)", (target,)
    ).fetchone()
    return count


def stored_count(connection: Connection, target: int) -> int:
    (count,) = connection.execute(
        "SELECT report_count FROM public.identifiers WHERE id = %s", (target,)
    ).fetchone()
    return count


def recompute(connection: Connection, target: int) -> None:
    connection.execute("SELECT public.recompute_identifier_status(%s)", (target,))


def cleanup_reports(connection: Connection, target: int, reporters: tuple[int, int]) -> None:
    with connection.transaction():
        connection.execute(
            "DELETE FROM public.reports WHERE identifier_id = %s AND reporter_id = ANY(%s)",
            (target, list(reporters)),
        )
        recompute(connection, target)


def claim_race(first: Connection, second: Connection, moderators: tuple[int, int]) -> None:
    queries = (ROOT / "db/queries/b_windows_ctes.sql").read_text(encoding="utf-8")
    for connection in (first, second):
        connection.execute(queries, prepare=False)

    for _ in range(CLAIM_RUNS):
        with first.transaction(force_rollback=True), second.transaction(force_rollback=True):
            first_claim = first.execute(
                "SELECT report_id FROM pg_temp.b5_claim_report(%s)", (moderators[0],)
            ).fetchone()
            assert first_claim is not None
            second_claim = second.execute(
                "SELECT report_id FROM pg_temp.b5_claim_report(%s)", (moderators[1],)
            ).fetchone()
            assert second_claim is not None and first_claim != second_claim


def show_lost_update(
    first: Connection, second: Connection, target: int, reporters: tuple[int, int]
) -> None:
    try:
        with second.transaction(force_rollback=True):
            inserted_report(second, target, reporters[1])
            with first.transaction():
                inserted_report(first, target, reporters[0])
                first_count = count_reporters(first, target)
                second_count = count_reporters(second, target)
                assert first_count == second_count == 3
                first.execute(
                    "UPDATE public.identifiers SET report_count = %s WHERE id = %s",
                    (first_count, target),
                )
            second.execute(
                "UPDATE public.identifiers SET report_count = %s WHERE id = %s",
                (second_count, target),
            )
            assert stored_count(second, target) == 3
            assert count_reporters(second, target) == 4
    finally:
        cleanup_reports(first, target, reporters)


def lock_identifier(connection: Connection, target: int) -> None:
    connection.execute("SELECT id FROM public.identifiers WHERE id = %s FOR UPDATE", (target,))


def file_and_recompute(connection: Connection, target: int, reporter: int) -> None:
    with connection.transaction():
        lock_identifier(connection, target)
        inserted_report(connection, target, reporter)
        recompute(connection, target)


def show_serialized_update(
    first: Connection, second: Connection, target: int, reporters: tuple[int, int]
) -> None:
    second_pid = second.info.backend_pid
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            with first.transaction():
                lock_identifier(first, target)
                pending = executor.submit(file_and_recompute, second, target, reporters[1])
                deadline = monotonic() + 3
                while monotonic() < deadline:
                    (blockers,) = first.execute(
                        "SELECT pg_blocking_pids(%s)", (second_pid,)
                    ).fetchone()
                    if first.info.backend_pid in blockers:
                        break
                    assert not pending.done(), (
                        "Second transaction finished without waiting for the lock"
                    )
                    sleep(0.02)
                else:
                    raise AssertionError("Second transaction never waited for the identifier lock")
                inserted_report(first, target, reporters[0])
                recompute(first, target)
            pending.result(timeout=5)
        assert stored_count(first, target) == count_reporters(first, target) == 4
    finally:
        cleanup_reports(first, target, reporters)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch-db", required=True)
    options = parser.parse_args()
    dsn = scratch_url(os.environ).get_secret_value()
    if urlsplit(dsn).path.removeprefix("/") != options.scratch_db:
        parser.error("The scratch database name must match TEST_DATABASE_URL.")

    with connect(dsn, autocommit=True) as first, connect(dsn, autocommit=True) as second:
        for connection in (first, second):
            connection.execute("SET statement_timeout = '5s'")
        moderators = tuple(
            row[0]
            for row in first.execute(
                """
                SELECT id FROM public.users WHERE role = 'moderator'
                    AND phone_normalized IN ('+265000000127', '+265000000128')
                ORDER BY phone_normalized
                """
            )
        )
        reporters = tuple(
            row[0]
            for row in first.execute(
                """
                SELECT id FROM public.users WHERE role = 'reporter'
                    AND phone_normalized IN ('+265000000114', '+265000000115')
                ORDER BY phone_normalized
                """
            )
        )
        target_row = first.execute(
            "SELECT id FROM public.identifiers WHERE type = 'phone' AND normalized_value = %s",
            ("+265000000203",),
        ).fetchone()
        assert target_row is not None and len(moderators) == len(reporters) == 2
        (target,) = target_row
        assert stored_count(first, target) == count_reporters(first, target) == 2
        assert first.execute(
            "SELECT count(*) FROM public.reports "
            "WHERE identifier_id = %s AND reporter_id = ANY(%s)",
            (target, list(reporters)),
        ).fetchone() == (0,), "Use a clean seeded scratch database"
        claim_race(first, second, moderators)
        print(f"PASS: {CLAIM_RUNS}/{CLAIM_RUNS} concurrent queue pairs claimed different rows")
        show_lost_update(first, second, target, reporters)
        print("PASS: unlocked cached counts stored 3 while 4 reporters were visible")
        show_serialized_update(first, second, target, reporters)
        print("PASS: the second writer waited and recompute stored all 4 reporters")
        assert stored_count(first, target) == count_reporters(first, target) == 2


if __name__ == "__main__":
    main()
