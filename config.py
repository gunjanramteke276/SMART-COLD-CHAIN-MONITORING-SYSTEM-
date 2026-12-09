"""
Environment-driven configuration management for Smart Cold Chain Monitoring System.
Supports Development, Testing, and Production (PostgreSQL) profiles.
"""
import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _resolve_database_uri(raw_uri: str | None) -> str:
    """Resolve database URI from environment, normalizing relative SQLite paths."""
    if not raw_uri:
        return f"sqlite:///{os.path.join(BASE_DIR, 'coldchain_orm.db')}"
    if raw_uri.startswith("postgres://"):
        # Normalize legacy Heroku/PostgreSQL scheme for SQLAlchemy 2.x
        return raw_uri.replace("postgres://", "postgresql+psycopg2://", 1)
    if raw_uri.startswith("sqlite:///") and not os.path.isabs(raw_uri[len("sqlite:///"):]):
        rel_path = raw_uri[len("sqlite:///"):]
        return f"sqlite:///{os.path.join(BASE_DIR, rel_path)}"
    return raw_uri


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "coldchain-hardware-key-2026")
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Security & session defaults
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # Legacy SQLite path for migration
    LEGACY_SQLITE_PATH = os.path.join(
        BASE_DIR, os.environ.get("LEGACY_SQLITE_PATH", "coldchain.db")
    )

    # Hardware & Cold Chain Thresholds
    DEFAULT_DEVICE_UID = os.environ.get("DEFAULT_DEVICE_UID", "ESP32-UNIT-01")
    ESP32_API_KEY = os.environ.get("ESP32_API_KEY", "").strip()
    ESP32_HEARTBEAT_TIMEOUT_SEC = int(os.environ.get("ESP32_HEARTBEAT_TIMEOUT_SEC", "20"))
    SAFE_TEMP_MIN_C = float(os.environ.get("SAFE_TEMP_MIN_C", "2.0"))
    SAFE_TEMP_MAX_C = float(os.environ.get("SAFE_TEMP_MAX_C", "8.0"))
    ALERT_COOLDOWN_SECONDS = int(os.environ.get("ALERT_COOLDOWN_SECONDS", "60"))
    MOCK_TELEMETRY_ENABLED = os.environ.get("MOCK_TELEMETRY_ENABLED", "0").lower() in ("1", "true", "yes")
    MOCK_TELEMETRY_INTERVAL_SECONDS = int(os.environ.get("MOCK_TELEMETRY_INTERVAL_SECONDS", "5"))
    MOCK_TELEMETRY_PROVIDER_FACTORY = None


class DevelopmentConfig(BaseConfig):
    DEBUG = os.environ.get("FLASK_DEBUG", "True").lower() in ("1", "true", "yes")
    MOCK_TELEMETRY_ENABLED = os.environ.get("MOCK_TELEMETRY_ENABLED", "0").lower() in ("1", "true", "yes")


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    MOCK_TELEMETRY_ENABLED = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False").lower() in ("1", "true", "yes")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(env_name: str | None = None):
    name = (env_name or os.environ.get("FLASK_ENV", "development")).lower()
    return CONFIG_MAP.get(name, DevelopmentConfig)
