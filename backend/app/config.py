"""Application configuration loaded from environment variables."""
from __future__ import annotations

import os
import socket
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_SQLITE_PATH = BACKEND_DIR / "krikbuzz_live.db"

_WEAK_SECRET_PREFIXES = (
    "dev-change-me",
    "change-me",
    "replace-with",
    "secret",
    "your-secret",
)


def normalize_database_url(url: str) -> str:
    """Normalize provider-supplied Postgres URLs to SQLAlchemy psycopg3 dialect."""
    cleaned = (url or "").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://"):]
    return cleaned


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    app_name: str = "Krikbuzz Live API"
    environment: str = "development"
    debug: bool = False
    instance_id: str = os.getenv("INSTANCE_ID", socket.gethostname())

    # Security / JWT
    jwt_secret_key: str = os.getenv("JWT_SECRET_KEY", "dev-change-me-krikbuzz-live-secret-key-2026")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # Database (PostgreSQL recommended in production; SQLite fallback for local dev/testing)
    database_url: str = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    # Optional Redis Pub/Sub for multi-instance WebSocket broadcasting
    redis_url: str | None = None

    # Google Gemini AI (NEVER expose to frontend)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"

    # External Cricket Data Provider (BACKEND ONLY — never expose CRICKET_API_KEY to frontend or logs)
    # Supported values: "demo" (default), "cricketdata", "sportmonks" (future adapter), "hybrid"
    cricket_data_provider: str = "demo"
    cricket_api_key: str | None = None
    cricket_api_base_url: str | None = None
    cricket_sync_enabled: bool = True
    cricket_sync_interval_seconds: float = 60.0
    cricket_sync_max_matches: int = 3
    cricket_provider_delayed: bool = True

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # Simulator
    simulator_enabled: bool = True
    simulator_interval_seconds: float = 3.0
    demo_match_id: str = "demo"
    demo_overs_limit: int = 20

    # Rate limits
    chat_rate_limit_max: int = 5
    chat_rate_limit_window_seconds: int = 10

    # Optional bootstrap admin credentials (read from env; never hardcoded in prod)
    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: str | None = None
    bootstrap_admin_name: str = "Krikbuzz Admin"

    @property
    def normalized_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def is_sqlite(self) -> bool:
        return self.normalized_database_url.startswith("sqlite")

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in ("production", "prod")

    def validate_production_config(self) -> List[str]:
        """Return list of configuration errors that are unsafe in production."""
        issues: List[str] = []
        if not self.is_production:
            return issues
        secret = (self.jwt_secret_key or "").strip()
        if len(secret) < 32 or any(secret.lower().startswith(p) for p in _WEAK_SECRET_PREFIXES):
            issues.append("JWT_SECRET_KEY must be a strong random secret (>= 32 chars) in production.")
        if "*" in self.cors_origin_list:
            issues.append("CORS_ORIGINS must specify explicit allowed domains (no wildcard '*') in production.")
        if self.is_sqlite:
            issues.append("DATABASE_URL should point to PostgreSQL in production (not SQLite).")
        if self.debug:
            issues.append("DEBUG must be false in production.")
        if self.bootstrap_admin_password and len(self.bootstrap_admin_password) < 12:
            issues.append("BOOTSTRAP_ADMIN_PASSWORD should be at least 12 characters in production.")
        if (self.cricket_data_provider or "demo").strip().lower() not in ("demo",) and not (self.cricket_api_key or "").strip():
            issues.append("CRICKET_DATA_PROVIDER is non-demo but CRICKET_API_KEY is empty; external sync will stay inactive.")
        return issues


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
