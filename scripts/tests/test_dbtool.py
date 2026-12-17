import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
try:
    import dbtool
finally:
    sys.path.remove(str(SCRIPTS))


class DbtoolTests(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.subprocess = self.enterContext(mock.patch.object(dbtool.subprocess, "run"))
        self.enterContext(mock.patch.object(dbtool.shutil, "which", return_value="psql"))
        self.enterContext(mock.patch.object(dbtool, "ROOT", self.root))
        self.environment = self.enterContext(
            mock.patch.dict(dbtool.os.environ, {"DB_NAME": "ona_dbtool_test"}, clear=True)
        )
        self.stdout = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.stderr = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.subprocess.return_value = self.psql_result("180007\n")

    def psql_result(self, stdout="", *, code=0, stderr=""):
        return dbtool.subprocess.CompletedProcess([], code, stdout, stderr)

    def write(self, relative_path, contents):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def test_rebuilds_empty_skeleton_using_quoted_database_name(self):
        self.subprocess.side_effect = [
            self.psql_result("180007\n"),
            self.psql_result(),
            self.psql_result(),
        ]
        self.assertEqual(dbtool.main(["rebuild"]), 0)
        version, drop, create = self.subprocess.call_args_list
        self.assertIn("ON_ERROR_STOP=1", version.args[0])
        self.assertEqual(drop.kwargs["env"]["PGDATABASE"], "postgres")
        self.assertEqual(create.kwargs["env"]["PGDATABASE"], "postgres")
        self.assertIn("db_name=ona_dbtool_test", drop.args[0])
        self.assertEqual(drop.kwargs["input"], 'DROP DATABASE IF EXISTS :"db_name";\n')
        self.assertEqual(create.kwargs["input"], 'CREATE DATABASE :"db_name";\n')

    def test_never_drops_or_rebuilds_a_system_database(self):
        self.environment["DB_NAME"] = "postgres"
        self.assertEqual(dbtool.main(["rebuild"]), 1)
        self.assertEqual(dbtool.main(["drop"]), 1)
        self.assertIn("system database", self.stderr.getvalue())
        self.subprocess.assert_not_called()

    def test_missing_ledger_schema_blocks_apply_and_rebuild_before_psql(self):
        self.write("db/migrations/001_test.sql", "SELECT 1;\n")
        self.assertEqual(dbtool.main(["apply", "001_test.sql"]), 1)
        self.assertEqual(dbtool.main(["rebuild"]), 1)
        self.assertIn("CR-001", self.stderr.getvalue())
        self.subprocess.assert_not_called()

    def test_refuses_remote_host_from_normal_environment(self):
        self.environment["DATABASE_URL"] = "postgresql://db.example.test/ona"
        self.assertEqual(dbtool.main(["drop"]), 1)
        self.assertIn("non-local database", self.stderr.getvalue())
        self.subprocess.assert_not_called()

    def test_refuses_override_of_validated_local_host(self):
        self.environment["DATABASE_URL"] = (
            "postgresql://localhost/ona?host=db.example.test"
        )
        self.assertEqual(dbtool.main(["status"]), 1)
        self.subprocess.assert_not_called()

    def test_database_name_mode_refuses_remote_pg_host(self):
        self.environment["PGHOST"] = "db.example.test"
        self.assertEqual(dbtool.main(["rebuild"]), 1)
        self.subprocess.assert_not_called()

    def test_remote_url_only_comes_from_its_designated_file(self):
        url = "postgresql://db.example.test/ona?sslmode=require"
        self.environment["REMOTE_DATABASE_URL"] = url
        self.write(".env", f"REMOTE_DATABASE_URL={url}\n")
        self.assertEqual(dbtool.main(["status", "--remote"]), 1)
        self.subprocess.assert_not_called()
        self.write(".env.remote", f"REMOTE_DATABASE_URL={url}\n")
        self.assertEqual(dbtool.main(["--remote", "status"]), 0)
        env = self.subprocess.call_args.kwargs["env"]
        self.assertEqual(env["PGHOST"], "db.example.test")
        self.assertEqual(env["PGSSLMODE"], "require")

    def test_refuses_bulk_seed_remotely_or_in_ci(self):
        self.assertEqual(dbtool.main(["seed", "--remote", "--bulk"]), 1)
        self.environment["CI"] = "true"
        self.assertEqual(dbtool.main(["seed", "--bulk"]), 1)
        self.subprocess.assert_not_called()

    def test_refuses_destructive_remote_operations(self):
        self.assertEqual(dbtool.main(["rebuild", "--remote"]), 1)
        self.assertEqual(dbtool.main(["drop", "--remote"]), 1)
        self.subprocess.assert_not_called()

    def test_password_is_not_in_command_arguments_or_failed_diagnostics(self):
        secret = "synthetic-dbtool-test-value"
        self.environment["DATABASE_URL"] = f"postgresql://ona:{secret}@localhost/ona"
        self.environment["PGHOSTADDR"] = "192.0.2.1"
        self.environment["PGSERVICE"] = "not-a-real-service"
        self.subprocess.return_value = self.psql_result(code=2, stderr=secret)
        self.assertEqual(dbtool.main(["status"]), 1)
        invocation = self.subprocess.call_args
        self.assertEqual(invocation.kwargs["env"]["PGPASSWORD"], secret)
        self.assertNotIn("PGHOSTADDR", invocation.kwargs["env"])
        self.assertNotIn("PGSERVICE", invocation.kwargs["env"])
        self.assertNotIn(secret, " ".join(invocation.args[0]))
        self.assertNotIn(secret, self.stderr.getvalue())

    def test_older_server_warns_on_16_and_stops_before_mutation_on_15(self):
        self.subprocess.return_value = self.psql_result("160007\n")
        self.assertEqual(dbtool.main(["status"]), 0)
        self.assertIn("PostgreSQL 16", self.stderr.getvalue())
        self.subprocess.reset_mock()
        self.subprocess.return_value = self.psql_result("150007\n")
        self.assertEqual(dbtool.main(["rebuild"]), 1)
        self.subprocess.assert_called_once()

    def test_sql_suite_fails_on_fail_line_even_if_psql_exits_zero(self):
        script = self.write("db/tests/assertions.sql", "SELECT 'FAIL: example';\n")
        self.subprocess.side_effect = [
            self.psql_result("180007\n"),
            self.psql_result("PASS: first\nFAIL: second\n"),
        ]
        self.assertEqual(dbtool.main(["test"]), 1)
        self.assertEqual(self.subprocess.call_args.args[0][-2:], ["-f", str(script)])
        self.assertIn("FAIL: assertions.sql", self.stderr.getvalue())

    def test_seed_passes_hmac_key_through_psql_environment(self):
        script = self.write("db/seed/dev_seed.sql", "SELECT 1;\n")
        self.environment["IDENTIFIER_HMAC_KEY"] = "synthetic-hmac-test-value"
        self.subprocess.side_effect = [self.psql_result("180007\n"), self.psql_result()]
        self.assertEqual(dbtool.main(["seed"]), 0)
        invocation = self.subprocess.call_args
        self.assertEqual(invocation.args[0][-4:], ["-f", "-", "-f", str(script)])
        self.assertEqual(
            invocation.kwargs["input"],
            "\\getenv identifier_hmac_key IDENTIFIER_HMAC_KEY\n",
        )
        self.assertNotIn("synthetic-hmac-test-value", " ".join(invocation.args[0]))


if __name__ == "__main__":
    unittest.main()
