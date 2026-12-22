import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("doctor", SCRIPTS / "doctor.py")
assert SPEC is not None and SPEC.loader is not None
doctor = importlib.util.module_from_spec(SPEC)
sys.modules["doctor"] = doctor
SPEC.loader.exec_module(doctor)

ENV_EXAMPLE = SCRIPTS.parent / ".env.example"
PASSWORD = "synthetic-test-password"
LOCAL_URL = f"postgresql://ona_local:{PASSWORD}@localhost:5432/ona_dev"
ALL_KEYS = {key: "x" for key in doctor.BACKEND_KEYS}


class FakePsql:
    def __init__(self, version_num="160016", failing_extension=None):
        self.version_num = version_num
        self.failing_extension = failing_extension
        self.calls = []

    def __call__(self, args, env, sql):
        self.calls.append((args, dict(env), sql))
        if sql == "show server_version_num":
            return doctor.Completed(0, self.version_num + "\n", "")
        if self.failing_extension and self.failing_extension in sql:
            return doctor.Completed(1, "", "ERROR:  extension is not available\n")
        return doctor.Completed(0, "", "")

    def statements(self):
        return [sql for _, _, sql in self.calls]


class ParseVersionTests(unittest.TestCase):
    def test_reads_major_minor_and_patch(self):
        self.assertEqual(doctor.parse_version("v24.11.0"), (24, 11, 0))

    def test_reads_the_first_version_in_a_psql_banner(self):
        banner = "psql (PostgreSQL) 16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)"
        self.assertEqual(doctor.parse_version(banner), (16, 16))

    def test_returns_none_without_a_version(self):
        self.assertIsNone(doctor.parse_version("not a version"))


class ToolVersionTests(unittest.TestCase):
    def test_python_312_passes(self):
        self.assertEqual(doctor.check_python((3, 12, 3)).level, doctor.OK)

    def test_python_314_fails_and_names_both_versions(self):
        finding = doctor.check_python((3, 14, 6))
        self.assertEqual(finding.level, doctor.FAIL)
        self.assertIn("3.12", finding.text)
        self.assertIn("3.14.6", finding.text)

    def check_node_reporting(self, banner):
        def runner(args, env):
            return doctor.Completed(0, banner, "")

        with mock.patch.object(doctor.shutil, "which", return_value="node"):
            return doctor.check_node(runner, {})

    def test_node_24_passes(self):
        self.assertEqual(self.check_node_reporting("v24.11.0\n").level, doctor.OK)

    def test_node_22_fails(self):
        finding = self.check_node_reporting("v22.1.0\n")
        self.assertEqual(finding.level, doctor.FAIL)
        self.assertIn("22.1.0", finding.text)

    def test_missing_node_fails(self):
        def runner(args, env):
            self.fail("node must not run")

        with mock.patch.object(doctor.shutil, "which", return_value=None):
            finding = doctor.check_node(runner, {})
        self.assertEqual(finding.level, doctor.FAIL)
        self.assertIn("not on PATH", finding.text)

    def test_postgres_16_warns_and_15_fails(self):
        self.assertEqual(doctor.server_version_finding(160016).level, doctor.WARN)
        self.assertEqual(doctor.server_version_finding(150005).level, doctor.FAIL)
        self.assertEqual(doctor.server_version_finding(180001).level, doctor.OK)


class EnvFileTests(unittest.TestCase):
    def folder(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        return Path(holder.name)

    def write(self, text):
        path = self.folder() / ".env"
        path.write_text(text, encoding="utf-8")
        return path

    def test_skips_comments_and_blank_lines(self):
        path = self.write("# comment\n\nENV=dev\n")
        self.assertEqual(doctor.read_env_file(path), {"ENV": "dev"})

    def test_strips_matching_quotes_and_keeps_equals_signs(self):
        url = "postgresql://u:p@h/db?a=b"
        path = self.write(f'JWT_SECRET="abc"\nDATABASE_URL={url}\n')
        values = doctor.read_env_file(path)
        self.assertEqual(values["JWT_SECRET"], "abc")
        self.assertEqual(values["DATABASE_URL"], url)

    def test_an_empty_value_counts_as_missing(self):
        path = self.write("ENV=\n")
        findings, _ = doctor.check_env(path, {}, ("ENV",))
        self.assertEqual([f.level for f in findings], [doctor.FAIL])

    def test_reports_each_missing_key_by_name_without_values(self):
        path = self.write("DATABASE_URL=" + LOCAL_URL + "\n")
        findings, _ = doctor.check_env(path, {}, ("DATABASE_URL", "JWT_SECRET", "ENV"))
        failed = [f.text for f in findings if f.level == doctor.FAIL]
        self.assertEqual(len(failed), 2)
        self.assertTrue(failed[0].startswith("JWT_SECRET"))
        self.assertTrue(failed[1].startswith("ENV"))
        self.assertFalse(any(PASSWORD in f.text for f in findings))

    def test_process_environment_fills_a_missing_key(self):
        path = self.folder() / ".env"
        findings, values = doctor.check_env(path, {"ENV": "ci"}, ("ENV",))
        self.assertEqual(values["ENV"], "ci")
        self.assertIn(doctor.WARN, [f.level for f in findings])
        self.assertNotIn(doctor.FAIL, [f.level for f in findings])

    def test_frontend_keys_are_required_once_the_frontend_exists(self):
        root = self.folder()
        self.assertEqual(doctor.required_keys(root), doctor.BACKEND_KEYS)
        (root / "frontend").mkdir()
        (root / "frontend" / "package.json").write_text("{}")
        self.assertEqual(
            doctor.required_keys(root), doctor.BACKEND_KEYS + doctor.FRONTEND_KEYS
        )


class DatabaseTests(unittest.TestCase):
    def test_parses_and_decodes_the_url(self):
        target = doctor.parse_database_url("postgresql://me:p%40ss@localhost:5433/db")
        expected = doctor.DatabaseTarget("localhost", "5433", "me", "p@ss")
        self.assertEqual(target, expected)

    def test_rejects_other_schemes(self):
        self.assertIsNone(doctor.parse_database_url("mysql://me@localhost/db"))

    def test_local_hosts_and_socket_directories_are_local(self):
        for host in ("localhost", "127.0.0.1", "::1", "", "/var/run/postgresql"):
            target = doctor.DatabaseTarget(host, "5432", "u", "p")
            self.assertTrue(doctor.is_local(target), host)

    def test_a_remote_host_is_refused_without_running_anything(self):
        url = f"postgresql://u:{PASSWORD}@ep-example.neon.example.test/db"
        runner = lambda args, env: self.fail("psql must not run")  # noqa: E731
        findings = doctor.check_database("psql", url, runner, {})
        self.assertEqual([f.level for f in findings], [doctor.FAIL])
        self.assertIn("CON-14", findings[0].text)

    def test_creates_checks_and_drops_the_scratch_database(self):
        runner = FakePsql()
        findings = doctor.check_database("psql", LOCAL_URL, runner, {})
        self.assertNotIn(doctor.FAIL, [f.level for f in findings])
        statements = runner.statements()
        self.assertEqual(statements[1], 'create database :"scratch"')
        binding = runner.calls[1][0][-3]
        self.assertRegex(binding, r"^scratch=ona_doctor_[0-9a-f]{8}$")
        for args, _, _ in runner.calls[2:4]:
            self.assertEqual(args[args.index("-d") + 1], binding.split("=")[1])
        for args, _, _ in runner.calls:
            self.assertIn("-w", args)
            self.assertEqual(args[-4:], ["-v", binding, "-f", "-"])
        self.assertEqual(
            statements[2:],
            [
                "create extension pgcrypto",
                "create extension pg_trgm",
                'drop database if exists :"scratch" with (force)',
            ],
        )

    def test_the_scratch_database_is_dropped_when_an_extension_fails(self):
        runner = FakePsql(failing_extension="pg_trgm")
        findings = doctor.check_database("psql", LOCAL_URL, runner, {})
        failed = [f.text for f in findings if f.level == doctor.FAIL]
        self.assertIn("pg_trgm", failed[0])
        self.assertTrue(runner.statements()[-1].startswith("drop database"))

    def test_cleanup_retries_the_same_scratch_database_once(self):
        psql = FakePsql()
        drops = []

        def run(args, env, sql):
            if sql.startswith("drop database"):
                drops.append((args, sql))
                if len(drops) == 1:
                    return doctor.Completed(1, "", "temporary failure")
            return psql(args, env, sql)

        findings = doctor.check_database("psql", LOCAL_URL, run, {})
        self.assertEqual(drops, [(psql.calls[-1][0], psql.statements()[-1])] * 2)
        self.assertFalse(any("was left behind" in finding.text for finding in findings))

    def test_the_password_goes_in_the_environment_never_in_the_arguments(self):
        runner = FakePsql()
        findings = doctor.check_database("psql", LOCAL_URL, runner, {})
        for args, env, _ in runner.calls:
            self.assertNotIn(PASSWORD, " ".join(args))
            self.assertEqual(env["PGPASSWORD"], PASSWORD)
        self.assertFalse(any(PASSWORD in f.text for f in findings))

    def test_an_unreachable_server_stops_before_creating_anything(self):
        def runner(args, env, sql):
            return doctor.Completed(2, "", "psql: error: connection refused\n")

        findings = doctor.check_database("psql", LOCAL_URL, runner, {})
        self.assertEqual([f.level for f in findings], [doctor.FAIL])
        self.assertIn("connection refused", findings[0].text)


class EnvExampleTests(unittest.TestCase):
    def keys(self):
        lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
        return [line for line in lines if line and not line.startswith("#")]

    def test_every_key_in_the_example_has_a_blank_value(self):
        for line in self.keys():
            key, _, value = line.partition("=")
            self.assertEqual(value, "", key)

    def test_the_example_lists_every_key_the_doctor_requires(self):
        names = {line.partition("=")[0] for line in self.keys()}
        required = set(doctor.BACKEND_KEYS) | set(doctor.FRONTEND_KEYS)
        self.assertLessEqual(required, names)

    def test_the_remote_database_url_is_not_an_active_key(self):
        names = {line.partition("=")[0] for line in self.keys()}
        self.assertNotIn("REMOTE_DATABASE_URL", names)


class DoctorIsolationTests(unittest.TestCase):
    def test_malformed_port_is_reported_without_showing_url(self):
        findings = doctor.check_database("psql", LOCAL_URL.replace("5432", "wrong"), mock.Mock(), {})
        self.assertEqual(findings[0].level, doctor.FAIL)
        self.assertNotIn(PASSWORD, findings[0].text)

    def test_client_overrides_and_raw_diagnostics_are_excluded(self):
        runner = mock.Mock(return_value=doctor.Completed(2, "", "connection refused " + PASSWORD))
        findings = doctor.check_database("psql", LOCAL_URL, runner, {"PGHOSTADDR": "192.0.2.1"})
        self.assertNotIn("PGHOSTADDR", runner.call_args.args[1])
        self.assertNotIn(PASSWORD, findings[0].text)


if __name__ == "__main__":
    unittest.main()
