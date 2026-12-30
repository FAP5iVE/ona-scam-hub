import pytest

from tests.database_setup import MUTABLE_TABLES, scratch_url

_TEST_URL = "postgresql://localhost/ona_test"
_CHECK_ENV = {"ENV": "test", "DATABASE_URL": _TEST_URL, "TEST_DATABASE_URL": _TEST_URL}


def test_scratch_url_accepts_the_check_runners_local_target() -> None:
    assert scratch_url(_CHECK_ENV).get_secret_value() == _TEST_URL


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://remote.example.test/ona_test",
        "postgresql://localhost:invalid/ona_test",
        "postgresql://localhost/ona_test?host=remote.example.test",
        "postgresql://localhost/ona_dev",
        "postgresql://localhost/postgres",
        "postgresql://localhost/template0",
        "postgresql://localhost/template1",
        "postgresql://localhost/%6fna_dev",
        "postgresql://localhost/",
        "",
    ],
)
def test_unsafe_target_is_refused_before_rebuild(url: str) -> None:
    environment = {"ENV": "test", "DATABASE_URL": url, "TEST_DATABASE_URL": url}
    with pytest.raises(ValueError, match="scratch-db"):
        scratch_url(environment)


@pytest.mark.parametrize(
    "changes",
    [
        {"ENV": "dev"},
        {"DATABASE_URL": "postgresql://localhost/ona_dev"},
        {"DB_NAME": "ona_dev"},
        {"PGHOSTADDR": "192.0.2.1"},
    ],
)
def test_ambiguous_target_is_refused_before_rebuild(changes: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="scratch-db"):
        scratch_url(_CHECK_ENV | changes)


def test_reset_preserves_audit_history_and_reference_tables() -> None:
    preserved = {
        "audit_log",
        "schema_migrations",
        "app_settings",
        "tags",
        "brands",
        "phone_prefixes",
    }
    assert preserved.isdisjoint(MUTABLE_TABLES)
