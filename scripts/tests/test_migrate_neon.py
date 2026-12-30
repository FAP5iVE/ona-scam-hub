import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from migrate_neon import DbtoolError, deployment_targets
finally:
    sys.path.pop(0)


def url(endpoint="ep-fixture", database="demo", options="sslmode=require"):
    return f"postgresql://fixture:synthetic@{endpoint}.eu-west-1.aws.neon.tech/{database}?{options}"


class DeploymentTargets(unittest.TestCase):
    def test_uses_direct_runtime_url_when_no_migration_url_is_given(self):
        runtime, migration = deployment_targets({"ENV": "demo", "DATABASE_URL": url()})
        self.assertEqual(runtime, migration)

    def test_supports_pooled_runtime_with_matching_direct_migration_url(self):
        runtime, migration = deployment_targets(
            {
                "ENV": "demo",
                "DATABASE_URL": url(endpoint="ep-fixture-pooler"),
                "NEON_MIGRATION_URL": url(),
            }
        )
        self.assertNotEqual(runtime.host, migration.host)
        self.assertEqual(runtime.database, migration.database)

    def test_refuses_unsuitable_migration_targets_without_echoing_urls(self):
        for overrides, message in (
            ({"ENV": "prod"}, "requires ENV=demo"),
            (
                {"DATABASE_URL": "postgresql://fixture:synthetic@localhost/demo"},
                "require TLS",
            ),
            ({"DATABASE_URL": url(options="sslmode=disable")}, "require TLS"),
            (
                {"DATABASE_URL": url(endpoint="ep-fixture-pooler")},
                "direct Neon endpoint",
            ),
            ({"NEON_MIGRATION_URL": url(database="other")}, "same Neon database"),
            ({"NEON_MIGRATION_URL": url(endpoint="ep-other")}, "same Neon database"),
        ):
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(DbtoolError, message) as failure,
            ):
                deployment_targets({"ENV": "demo", "DATABASE_URL": url()} | overrides)
            self.assertNotIn("synthetic", str(failure.exception))

    def test_rejects_non_demo_before_opening_any_database_connection(self):
        with patch("migrate_neon.connect") as connect:
            with self.assertRaises(DbtoolError):
                deployment_targets({"ENV": "dev", "DATABASE_URL": url()})
            connect.assert_not_called()
