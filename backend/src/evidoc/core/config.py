from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EVIDOC_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    environment: Literal["local", "test"] = "local"
    db_host: str = Field(default="127.0.0.1", min_length=1)
    db_port: int = Field(default=55432, ge=1, le=65535)
    db_name: Literal["evidoc"] = "evidoc"
    db_user: Literal["evidoc_runtime"] = "evidoc_runtime"
    db_password: SecretStr
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    inference_mode: Literal["mock"] = "mock"

    @field_validator("db_password")
    @classmethod
    def require_generated_password(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if len(raw) < 32 or "REPLACE" in raw or raw.lower() in {"password", "changeme"}:
            raise ValueError("a generated database password of at least 32 characters is required")
        return value

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
