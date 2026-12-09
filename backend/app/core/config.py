"""Application settings, read from environment or backend/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEV_SECRET = "dev-only-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Smart Cold Chain Monitoring System"
    app_env: str = "development"
    api_prefix: str = "/api"

    secret_key: str = ""
    database_url: str = "mysql+pymysql://coldchain_user:change-me@127.0.0.1:3306/coldchain"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    access_token_minutes: int = 15
    refresh_token_days: int = 7
    password_min_length: int = 10

    @field_validator("app_env")
    @classmethod
    def _known_env(cls, value: str) -> str:
        allowed = {"development", "test", "staging", "production"}
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}")
        return normalized

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def signing_key(self) -> str:
        """Return the JWT signing key. Production must set SECRET_KEY."""
        if self.secret_key.strip():
            return self.secret_key.strip()
        if self.is_production:
            raise RuntimeError("SECRET_KEY must be set when APP_ENV=production.")
        return DEV_SECRET

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def docs_enabled(self) -> bool:
        return not self.is_production


@lru_cache
def get_settings() -> Settings:
    return Settings()
