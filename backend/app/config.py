import json
import re
from hmac import compare_digest
from itertools import combinations
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    Field,
    HttpUrl,
    PositiveInt,
    PostgresDsn,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    NoDecode,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_ENV,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        dotenv_filtering="only_existing",
        extra="ignore",
        hide_input_in_errors=True,
        case_sensitive=True,
    )

    DATABASE_URL: SecretStr = Field(repr=False)
    IDENTIFIER_HMAC_KEY: SecretStr = Field(repr=False)
    JWT_SECRET: SecretStr = Field(repr=False)
    PROXY_SHARED_SECRET: SecretStr = Field(repr=False)
    ENV: Literal["dev", "test", "demo", "prod"]
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    OTP_SENDER: Literal["console"] | None = None
    ACCESS_TOKEN_TTL_MINUTES: PositiveInt = 15
    REFRESH_TOKEN_TTL_DAYS: PositiveInt = 14
    DB_POOL_MAX: PositiveInt = 5
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # A whitespace-only process value must not mask a value from the shared file.
        for source in (env_settings, dotenv_settings):
            if isinstance(source, EnvSettingsSource):
                source.env_vars = {k: v for k, v in source.env_vars.items() if v and v.strip()}
        return init_settings, env_settings, dotenv_settings

    @field_validator("DATABASE_URL")
    @classmethod
    def _postgres_url(cls, value: SecretStr) -> SecretStr:
        url = value.get_secret_value()
        try:
            dsn = PostgresDsn(url)
        except ValidationError:
            raise ValueError("expected a PostgreSQL URL") from None
        if dsn.scheme not in {"postgres", "postgresql"} or any(c.isspace() for c in url):
            raise ValueError("expected a PostgreSQL URL")
        return value

    @field_validator("IDENTIFIER_HMAC_KEY", "JWT_SECRET", "PROXY_SHARED_SECRET")
    @classmethod
    def _nonblank(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def _uppercase(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _decode_origins(cls, value: object) -> object:
        if isinstance(value, str):
            try:
                return json.loads(value)
            except ValueError:
                raise ValueError("expected a JSON list of origins") from None
        return value

    @field_validator("CORS_ORIGINS")
    @classmethod
    def _explicit_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            # Check the raw authority before URL normalization can discard a path.
            if not re.fullmatch(r"https?://[^*/\\?#@%\s]+(?<!:)", origin, re.I):
                raise ValueError("expected an explicit HTTP(S) origin")
            try:
                HttpUrl(origin)
            except ValidationError:
                raise ValueError("invalid HTTP(S) origin") from None
        return origins

    @model_validator(mode="after")
    def _check_secrets_and_sender(self) -> Self:
        keys = self.IDENTIFIER_HMAC_KEY, self.JWT_SECRET, self.PROXY_SHARED_SECRET
        for left, right in combinations(keys, 2):
            if compare_digest(left.get_secret_value().encode(), right.get_secret_value().encode()):
                raise ValueError(
                    "IDENTIFIER_HMAC_KEY, JWT_SECRET and PROXY_SHARED_SECRET must differ"
                )
        if self.ENV == "prod":
            if self.OTP_SENDER is not None:
                raise ValueError("OTP_SENDER must be unset in prod")
        else:
            self.OTP_SENDER = "console"
        return self
