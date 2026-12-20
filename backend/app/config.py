"""Environment-based configuration for BriefReady backend (Phase 4)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _parse_cors_origins(raw: str) -> list[str]:
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["http://localhost:3000"]


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "sqlite:///./briefready_dev.db"
        )
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_cors_origins(
            os.getenv("CORS_ORIGINS", "http://localhost:3000")
        )
    )
    max_source_chars: int = field(
        default_factory=lambda: int(os.getenv("MAX_SOURCE_CHARS", "10000"))
    )
    environment: str = field(
        default_factory=lambda: os.getenv("BRIEFREADY_ENV", "development")
    )
    generation_provider: str = field(
        default_factory=lambda: os.getenv("GENERATION_PROVIDER", "rules-engine").strip().lower()
    )
    gemini_api_key: str | None = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY") or None
    )
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    )
    gemini_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("GEMINI_TIMEOUT_SECONDS", "20"))
    )
    gemini_max_retries: int = field(
        default_factory=lambda: int(os.getenv("GEMINI_MAX_RETRIES", "1"))
    )


def get_settings() -> Settings:
    return Settings()
