import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import ROOT_ENV, Settings
from app.main import create_app

pytestmark = pytest.mark.usefixtures("synthetic_settings")


def test_settings_support_programmatic_overrides_without_dotenv() -> None:
    settings = Settings(_env_file=None, LOG_LEVEL="wArNiNg", CORS_ORIGINS=["http://localhost:3000"])
    assert settings.ENV == "test"
    assert settings.LOG_LEVEL == "WARNING"
    assert settings.OTP_SENDER == "console"
    assert settings.ACCESS_TOKEN_TTL_MINUTES == 15
    assert settings.REFRESH_TOKEN_TTL_DAYS == 14
    assert settings.DB_POOL_MAX == 5
    assert settings.CORS_ORIGINS == ["http://localhost:3000"]
    for key in ("DATABASE_URL", "JWT_SECRET", "IDENTIFIER_HMAC_KEY", "PROXY_SHARED_SECRET"):
        assert os.environ[key] not in repr(settings)


def test_process_overrides_file_and_blanks_leave_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert ROOT_ENV == Path(__file__).resolve().parents[3] / ".env"
    config = tmp_path / "synthetic.cfg"
    config.write_text(
        'ENV=demo\nAPP_ENV=unused\nCORS_ORIGINS=["https://example.test"]\nDB_POOL_MAX=\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("LOG_LEVEL", "   ")
    monkeypatch.setenv("CORS_ORIGINS", "  ")
    settings = Settings(_env_file=config)
    assert settings.ENV == "test"
    assert settings.CORS_ORIGINS == ["https://example.test"]
    assert settings.DB_POOL_MAX == 5
    assert settings.LOG_LEVEL == "INFO"


def test_blank_programmatic_secret_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must not be blank"):
        Settings(**{"JWT_SECRET": "  "})


@pytest.mark.parametrize(
    "key", ["ENV", "DATABASE_URL", "IDENTIFIER_HMAC_KEY", "JWT_SECRET", "PROXY_SHARED_SECRET"]
)
def test_startup_names_missing_keys_without_disclosing_values(
    key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", os.environ["DATABASE_URL"])
    monkeypatch.delenv(key)
    with pytest.raises(ValidationError, match=key) as error:
        create_app()
    assert "Field required" in str(error.value)
    for field in ("TEST_DATABASE_URL", "JWT_SECRET", "IDENTIFIER_HMAC_KEY", "PROXY_SHARED_SECRET"):
        if field != key:
            assert os.environ[field] not in str(error.value)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("ENV", "staging"),
        ("DATABASE_URL", "postgresql://"),
        ("DATABASE_URL", "postgresql://example.test:badport"),
        ("DATABASE_URL", "postgresql+asyncpg://example.test/db"),
        ("DATABASE_URL", "postgresql://example.test/bad name"),
        ("JWT_SECRET", "   "),
        ("LOG_LEVEL", "VERBOSE"),
        ("OTP_SENDER", "external"),
        ("DB_POOL_MAX", "0"),
        ("ACCESS_TOKEN_TTL_MINUTES", "-1"),
        ("REFRESH_TOKEN_TTL_DAYS", "1.5"),
        ("CORS_ORIGINS", "malformed"),
        ("CORS_ORIGINS", "{}"),
        ("CORS_ORIGINS", '["*"]'),
        ("CORS_ORIGINS", '["https://*.example.test"]'),
        ("CORS_ORIGINS", '["http://localhost:99999"]'),
        ("CORS_ORIGINS", '["https://example.test/path"]'),
        ("CORS_ORIGINS", '["https://example.test?query"]'),
        ("CORS_ORIGINS", '["https://example.test#fragment"]'),
        ("CORS_ORIGINS", '["https://user@example.test"]'),
        ("CORS_ORIGINS", '["ftp://example.test"]'),
    ],
)
def test_invalid_settings_fail_before_boot(
    key: str, value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(ValidationError, match=key) as error:
        create_app()
    assert "input_value" not in str(error.value)
    if key == "DATABASE_URL":
        assert value not in str(error.value)


def test_keys_must_be_distinct(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", os.environ["PROXY_SHARED_SECRET"])
    with pytest.raises(ValidationError, match="must differ") as error:
        Settings()
    assert os.environ["JWT_SECRET"] not in str(error.value)


def test_production_never_uses_the_console_sender(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENV", "prod")
    assert Settings().OTP_SENDER is None
    monkeypatch.setenv("OTP_SENDER", "console")
    with pytest.raises(ValidationError, match="OTP_SENDER"):
        create_app()
