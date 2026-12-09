"""
Configuration for the Smart Cold Chain Monitoring System.

Reads settings from environment variables (optionally from a .env file) and
provides development, testing and production profiles.
"""
import os
from datetime import timedelta

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _database_uri() -> str:
    """Return the SQLAlchemy database URI, normalized for SQLite paths."""
    raw = (os.environ.get("DATABASE_URL") or "").strip()
    if not raw:
        return f"sqlite:///{os.path.join(BASE_DIR, 'coldchain_orm.db')}"
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg2://", 1)
    if raw.startswith("sqlite:///") and not os.path.isabs(raw[len("sqlite:///"):]):
        path = os.path.join(BASE_DIR, raw[len("sqlite:///"):])
        return f"sqlite:///{path}"
    return raw


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "coldchain-development-key")
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Session cookie hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # Cold chain limits (WHO 2-8 C corridor)
    SAFE_TEMP_MIN_C = float(os.environ.get("SAFE_TEMP_MIN_C", "2.0"))
    SAFE_TEMP_MAX_C = float(os.environ.get("SAFE_TEMP_MAX_C", "8.0"))
    SAFE_HUMIDITY_MIN_PCT = float(os.environ.get("SAFE_HUMIDITY_MIN_PCT", "30.0"))
    SAFE_HUMIDITY_MAX_PCT = float(os.environ.get("SAFE_HUMIDITY_MAX_PCT", "75.0"))

    # Device integration
    DEFAULT_DEVICE_UID = os.environ.get("DEFAULT_DEVICE_UID", "ESP32-UNIT-01")
    ESP32_API_KEY = os.environ.get("ESP32_API_KEY", "").strip()
    ESP32_HEARTBEAT_TIMEOUT_SEC = int(os.environ.get("ESP32_HEARTBEAT_TIMEOUT_SEC", "20"))
    ALERT_COOLDOWN_SECONDS = int(os.environ.get("ALERT_COOLDOWN_SECONDS", "60"))

    # Simulated sensor source
    MOCK_TELEMETRY_ENABLED = _env_bool("MOCK_TELEMETRY_ENABLED", False)
    MOCK_TELEMETRY_INTERVAL_SECONDS = int(os.environ.get("MOCK_TELEMETRY_INTERVAL_SECONDS", "5"))


class DevelopmentConfig(BaseConfig):
    DEBUG = _env_bool("FLASK_DEBUG", True)


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    MOCK_TELEMETRY_ENABLED = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", False)

    def __init__(self):
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY must be set in production.")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(env_name: str | None = None):
    name = (env_name or os.environ.get("FLASK_ENV", "development")).lower()
    return CONFIG_MAP.get(name, DevelopmentConfig)
