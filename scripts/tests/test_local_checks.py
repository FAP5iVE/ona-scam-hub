import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import local_checks, local_review


class BackendCoverageTest(unittest.TestCase):
    def test_coverage_floors_compare_exact_statement_and_branch_ratios(self):
        general = {
            "covered_lines": 80, "num_statements": 100,
            "covered_branches": 70, "num_branches": 100,
        }
        protected = {
            "covered_lines": 90, "num_statements": 100,
            "covered_branches": 85, "num_branches": 100,
        }
        for change in (None, "statement", "branch"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as scratch:
                summary = dict(protected)
                if change == "statement":
                    summary.update(covered_lines=899, num_statements=1000)
                if change == "branch":
                    summary.update(covered_branches=849, num_branches=1000)
                report = Path(scratch) / "coverage.json"
                report.write_text(json.dumps({
                    "totals": general,
                    "files": {"app/domain/normalization.py": {"summary": summary}},
                }), encoding="utf-8")
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    rc = local_checks.backend_coverage(report)
                self.assertEqual(rc, 0 if change is None else 1)
                if change is not None:
                    self.assertIn(f"app/domain/normalization.py {change} coverage", output.getvalue())


class ScratchDatabaseTest(unittest.TestCase):
    def test_replaces_owner_database_settings_only_with_the_explicit_local_target(self):
        env = {
            "DATABASE_URL": "postgresql://owner@example.test/owner",
            "DB_NAME": "ona_dev",
            "PGHOSTADDR": "192.0.2.1",
            "REMOTE_DATABASE_URL": "postgresql://owner@example.test/remote",
            "TEST_DATABASE_URL": "postgresql://localhost/ona_test_worker",
            "PATH": "tools-path",
        }
        checked = local_checks.scratch_environment(env, "ona_test_worker")
        self.assertEqual(checked["DATABASE_URL"], env["TEST_DATABASE_URL"])
        self.assertEqual(checked["DB_NAME"], "")
        self.assertEqual(checked["REMOTE_DATABASE_URL"], "")
        self.assertNotIn("PGHOSTADDR", checked)
        self.assertEqual(checked["PATH"], "tools-path")

    def test_refuses_implicit_remote_overridden_or_reserved_targets(self):
        cases = (
            ("", "postgresql://localhost/ona_test"),
            ("ona_test", "postgresql://remote.example.test/ona_test"),
            ("ona_test", "postgresql://localhost/ona_test?host=remote.example.test"),
            ("ona_test", "postgresql://localhost:invalid/ona_test"),
            ("ona_test", "postgresql://localhost/ona_dev"),
            ("ona_dev", "postgresql://localhost/ona_dev"),
            ("postgres", "postgresql://localhost/postgres"),
        )
        for name, url in cases:
            with self.subTest(name=name, url=url):
                self.assertIsNone(local_checks.scratch_environment({"TEST_DATABASE_URL": url}, name))

    def test_rebuild_failure_cannot_report_seed_or_sql_tests_as_run(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            for relative in ("scripts/dbtool.py", "db/seed/dev_seed.sql", "db/tests/assert.sql"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            env = {"TEST_DATABASE_URL": "postgresql://localhost/ona_test"}
            with patch.object(local_checks.shutil, "which", return_value="psql"):
                with patch.object(local_checks, "run_check", return_value=1) as run:
                    self.assertEqual(local_checks.database_checks(root, env, "ona_test", explicit=True), 1)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[1][-1], "rebuild")

    def test_explicit_scratch_rebuild_runs_on_empty_sql_skeleton(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "scripts").mkdir()
            (root / "scripts/dbtool.py").touch()
            env = {"TEST_DATABASE_URL": "postgresql://localhost/ona_test"}
            with (
                patch.object(local_checks.shutil, "which", return_value="psql"),
                patch.object(local_checks, "run_check", return_value=0) as run,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(local_checks.database_checks(root, env, "ona_test", explicit=False), 0)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[1][-1], "rebuild")


class CheckStatusTest(unittest.TestCase):
    def test_missing_required_entrypoints_make_full_run_nonzero(self):
        with tempfile.TemporaryDirectory() as scratch:
            stream = io.StringIO()
            with (
                patch.object(local_checks, "ROOT", Path(scratch)),
                patch.object(local_checks, "secret_scan", return_value=0),
                contextlib.redirect_stdout(stream),
            ):
                self.assertEqual(local_checks.main([]), 2)
        self.assertIn("BLOCKED: guards", stream.getvalue())
        self.assertIn("BLOCKED: database", stream.getvalue())
        self.assertIn("SKIP: backend", stream.getvalue())
        self.assertIn("SKIP: frontend", stream.getvalue())

    def test_a_failed_command_is_not_a_pass_and_its_output_is_not_logged(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            status = local_checks.run_check(
                "synthetic check", [sys.executable, "-c", "print('fixture value'); raise SystemExit(3)"],
                Path.cwd(), dict(os.environ),
            )
        self.assertEqual(status, 1)
        self.assertEqual(stream.getvalue(), "FAIL: synthetic check (exit 3)\n")

    def test_each_stack_check_can_fail_the_group(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            for relative in ("backend/pyproject.toml", "frontend/package.json"):
                path = root / relative
                path.parent.mkdir()
                path.touch()
            (root / "frontend/node_modules").mkdir()
            groups = (
                (
                    lambda: local_checks.backend_checks(root, {}, None, explicit=True),
                    ("backend lint", "backend format", "backend types", "backend tests and coverage"),
                ),
                (
                    lambda: local_checks.frontend_checks(root, {}, explicit=True),
                    ("frontend types", "frontend lint", "frontend format", "frontend unit tests",
                     "frontend build", "frontend browser tests"),
                ),
            )
            with (
                patch.object(local_checks.sys, "version_info", (3, 12)),
                patch.object(local_checks.shutil, "which", return_value="fixture-tool"),
                patch.object(local_checks.subprocess, "check_output", return_value=b"v24.0.0"),
            ):
                for run_group, labels in groups:
                    for failing_label in labels:
                        with self.subTest(check=failing_label):
                            with patch.object(local_checks, "run_check",
                                              side_effect=lambda label, *_: int(label == failing_label)):
                                self.assertEqual(run_group(), 1)

    def test_secret_scan_reports_path_and_line_but_never_the_value(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            fake_key = "-----BEGIN " + "PRIVATE KEY-----"
            path = root / "tracked.txt"
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            path.write_text("ordinary text\n", encoding="utf-8")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 0)
                path.write_text(fake_key + "\n", encoding="utf-8")
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 1)
            self.assertIn("possible secret at tracked.txt:1", stream.getvalue())
            self.assertNotIn(fake_key, stream.getvalue())

    def test_secret_scan_checks_staged_content_after_working_file_is_cleaned(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            path = root / "tracked.txt"
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            path.write_text("-----BEGIN " + "PRIVATE KEY-----\n", encoding="utf-8")
            subprocess.run(["git", "add", "tracked.txt"], cwd=root, check=True)
            path.write_text("ordinary text\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 1)

    def test_secret_scan_rejects_force_added_credential_files_by_name(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / ".gitignore").write_text(
                (local_checks.ROOT / ".gitignore").read_text(encoding="utf-8"), encoding="utf-8"
            )
            (root / ".env.example").write_text("JWT_SECRET=\n", encoding="utf-8")
            (root / ".env.local").write_bytes(b"synthetic")
            (root / "env.zip").write_bytes(b"synthetic")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 0)
                subprocess.run(["git", "add", "-f", ".env.local", "env.zip"], cwd=root, check=True)
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 1)
            self.assertIn("credential file must stay out of Git: .env.local", stream.getvalue())
            self.assertIn("credential file must stay out of Git: env.zip", stream.getvalue())
            self.assertNotIn("synthetic", stream.getvalue())

    def test_secret_scan_checks_newly_staged_archive_but_not_ordinary_archive_files(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            archive = root / "archive"
            archive.mkdir()
            path = archive / "legacy.txt"
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            path.write_text("-----BEGIN " + "PRIVATE KEY-----\n", encoding="utf-8")
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 0)
                subprocess.run(["git", "add", "archive/legacy.txt"], cwd=root, check=True)
                self.assertEqual(local_checks.secret_scan(root, dict(os.environ)), 1)
            self.assertIn("possible secret at archive/legacy.txt:1", stream.getvalue())


class LocalReviewTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Review fixture")
        self.git("config", "user.email", "fixture@example.test")
        self.git("config", "commit.gpgsign", "false")
        self.commit_text("base\n")
        self.base = self.head()
        self.commit_text("candidate\n")
        self.record = self.root.parent / "review.json"
        self.handoff = local_review.candidate(self.root, self.base) | {
            "task": "ARC-06", "author": "builder", "reviewer": "reviewer", "verdict": "approved",
        }

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, encoding="utf-8")

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def commit_text(self, contents):
        (self.root / "candidate.txt").write_text(contents, encoding="utf-8")
        self.git("add", "candidate.txt")
        self.git("commit", "-qm", "fixture")

    def verify(self, expected_reviewer="reviewer"):
        self.record.write_text(json.dumps(self.handoff), encoding="utf-8")
        local_review.verify_review(self.root, self.base, self.record, "ARC-06", "builder", expected_reviewer)

    def test_independent_approval_is_tied_to_the_exact_commit(self):
        self.verify()
        self.commit_text("revised after approval\n")
        with self.assertRaisesRegex(local_review.ReviewError, "reviewed candidate"):
            self.verify()

    def test_record_cannot_be_reused_after_base_changes(self):
        self.handoff["base"] = "0" * 40
        with self.assertRaisesRegex(local_review.ReviewError, "reviewed base"):
            self.verify()

    def test_self_review_and_nonapproval_are_rejected(self):
        with self.assertRaisesRegex(local_review.ReviewError, "did not author"):
            self.verify(expected_reviewer=" BUILDER ")
        self.handoff["verdict"] = "needs changes"
        with self.assertRaisesRegex(local_review.ReviewError, "assigned verdict"):
            self.verify()

    def test_missing_review_blocks_integration(self):
        with self.assertRaisesRegex(local_review.ReviewError, "Missing or invalid"):
            local_review.verify_review(self.root, self.base, self.record, "ARC-06", "builder", "reviewer")

    def test_dirty_worktree_is_not_the_reviewed_commit(self):
        (self.root / "added.txt").write_text("not reviewed\n", encoding="utf-8")
        with self.assertRaisesRegex(local_review.ReviewError, "not clean"):
            self.verify()


class WaveZeroChecks(unittest.TestCase):
    def test_development_database_is_never_a_scratch_target(self):
        env = {"TEST_DATABASE_URL": "postgresql://localhost/other_dev"}
        for source in ({"DATABASE_URL": "postgresql://127.0.0.1/other%5Fdev"}, {"DB_NAME": "other_dev"}):
            with self.subTest(source=source):
                self.assertIsNone(local_checks.scratch_environment(env | source, "other_dev"))

    def test_scratch_check_reads_only_local_database_settings_and_respects_process_override(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text(
                "TEST_DATABASE_URL=postgresql://localhost/ona_test\nJWT_SECRET=unused\n", encoding="utf-8",
            )
            with (
                patch.object(local_checks, "ROOT", root),
                patch.dict(os.environ, {}, clear=True),
                patch.object(local_checks, "database_checks", return_value=0) as check,
            ):
                for name in ("ona_test", "other_test"):
                    if name == "other_test":
                        os.environ["TEST_DATABASE_URL"] = "postgresql://localhost/other_test"
                    self.assertEqual(local_checks.main(["--group", "database", "--scratch-db", name]), 0)
                    env = check.call_args.args[1]
                    self.assertEqual(env["TEST_DATABASE_URL"], f"postgresql://localhost/{name}")
                    self.assertNotIn("JWT_SECRET", env)

    def test_each_guard_or_tooling_failure_blocks_the_group(self):
        for failed in ("repository guards", "guard fixtures", "tooling tests"):
            with self.subTest(failed=failed), patch.object(
                local_checks, "run_check", side_effect=lambda label, *_: int(label == failed)
            ):
                self.assertEqual(local_checks.guard_checks(local_checks.ROOT, {}), 1)

    def test_test_database_credentials_are_scanned(self):
        self.assertEqual(local_checks.secret_lines(b"TEST_DATABASE_URL=postgresql://localhost/ona_test"), {1})
        self.assertEqual(local_checks.secret_lines(b"TEST_DATABASE_URL="), set())
