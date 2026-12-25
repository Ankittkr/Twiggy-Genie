from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def normalize_database_url(raw_url: str) -> str:
    """Ensure PostgreSQL URLs use psycopg v3 driver for SQLAlchemy 2.x."""
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+psycopg://", 1)
    if raw_url.startswith("postgresql://") and "+psycopg" not in raw_url:
        return raw_url.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = "Twiggy Genie Commerce API"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = Field(default="postgresql+psycopg://postgres:postgres@localhost:5432/twiggy_genie")

    # Auth / JWT
    jwt_secret_key: str = Field(default="dev-only-change-me-in-production-32-bytes-minimum")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 120

    # Delivery / Order rules
    avg_travel_speed_kmh: float = 25.0
    fallback_travel_minutes: int = 15
    delivery_fee_base: float = 30.0
    high_value_threshold: float = 2000.0
    confirmation_ttl_minutes: int = 10
    unknown_allergen_policy: Literal["warn", "reject"] = "reject"

    # Dataset
    data_dir: str = str(PROJECT_ROOT / "data")

    # LLM Provider
    llm_provider: Literal["groq", "gemini"] = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # MCP Server
    mcp_server_url: str = "http://127.0.0.1:8001/mcp"
    mcp_mount_in_api: bool = True

    @property
    def sqlalchemy_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_gemini_key(self) -> str:
        return self.gemini_api_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
