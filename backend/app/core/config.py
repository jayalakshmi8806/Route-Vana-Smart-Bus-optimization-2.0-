"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for RouteVana backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "RouteVana"
    APP_ENV: str = "development"
    APP_DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = (
        "http://localhost:3000,http://localhost:4173,http://localhost:4174,"
        "http://localhost:5173,http://localhost:8080,http://127.0.0.1:4173,http://127.0.0.1:4174"
    )

    # Database
    DATABASE_URL: str = "sqlite:///./routevana_local.db"

    # Security & Rate Limiting
    QR_SIGNING_SECRET: str = "dev-only-insecure-secret-change-me"
    RATE_LIMIT_PER_MINUTE: int = 120

    # Firebase Auth & Firestore
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_CREDENTIALS_PATH: str = ""

    # External Integration Flags
    PAYMENT_SANDBOX_MODE: bool = True
    GPS_SIMULATOR_ENABLED: bool = True
    AI_MODEL_EXPERIMENTAL_MODE: bool = True

    @field_validator("APP_ENV")
    @classmethod
    def validate_env(cls, value: str) -> str:
        normalized = value.strip().lower()
        allowed = {"development", "test", "staging", "production"}
        if normalized not in allowed:
            raise ValueError(f"APP_ENV must be one of {sorted(allowed)}")
        return normalized

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def assert_production_safety(self) -> None:
        """Fail fast if unsafe defaults are active in staging/production."""
        if self.APP_ENV in {"staging", "production"}:
            if not self.QR_SIGNING_SECRET or "change-me" in self.QR_SIGNING_SECRET or "replace-with" in self.QR_SIGNING_SECRET:
                raise RuntimeError("QR_SIGNING_SECRET must be set to a strong secret in staging/production.")
            if self.DATABASE_URL.startswith("sqlite"):
                raise RuntimeError("SQLite is not permitted in staging/production; configure PostgreSQL/PostGIS.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
