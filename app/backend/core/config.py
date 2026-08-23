from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./data/investment.db"

    # ── SEC EDGAR ─────────────────────────────────────────────────────────
    sec_user_agent: str = "AI Investment Research Platform contact@example.com"

    # ── AI ────────────────────────────────────────────────────────────────
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"

    # ── App ───────────────────────────────────────────────────────────────
    log_level: str = "INFO"
    environment: str = "development"


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    return AppConfig()
