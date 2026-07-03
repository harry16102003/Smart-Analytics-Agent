import logging
import os
import secrets
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _origins() -> tuple[str, ...]:
    value = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return tuple(origin.strip() for origin in value.split(",") if origin.strip())


def _approval_secret() -> str:
    value = os.getenv("APPROVAL_SECRET")
    if value and len(value) >= 32:
        return value
    logger.warning(
        "APPROVAL_SECRET is missing or too short; using an ephemeral development secret."
    )
    return secrets.token_urlsafe(48)


@dataclass(frozen=True)
class Settings:
    app_name: str = "Smart Analytics API"
    environment: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    gemini_api_key: str | None = field(default_factory=lambda: os.getenv("GEMINI_API_KEY"))
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
    gemini_summaries: bool = field(
        default_factory=lambda: os.getenv("GEMINI_SUMMARIES", "false").lower()
        in {"1", "true", "yes"}
    )
    db_host: str = field(default_factory=lambda: os.getenv("DB_HOST", "127.0.0.1"))
    db_port: int = field(default_factory=lambda: _int_env("DB_PORT", 3306))
    db_user: str = field(default_factory=lambda: os.getenv("DB_USER", "analytics_reader"))
    db_password: str = field(default_factory=lambda: os.getenv("DB_PASSWORD", ""))
    db_name: str = field(default_factory=lambda: os.getenv("DB_NAME", "smart_analytics"))
    db_ssl_ca: str | None = field(default_factory=lambda: os.getenv("DB_SSL_CA") or None)
    approval_secret: str = field(default_factory=_approval_secret)
    approval_ttl_seconds: int = field(default_factory=lambda: _int_env("APPROVAL_TTL_SECONDS", 300))
    query_timeout_ms: int = field(default_factory=lambda: _int_env("QUERY_TIMEOUT_MS", 5000))
    max_result_rows: int = field(default_factory=lambda: _int_env("MAX_RESULT_ROWS", 200))
    cors_origins: tuple[str, ...] = field(default_factory=_origins)


settings = Settings()
