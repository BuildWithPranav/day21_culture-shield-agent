from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Culture Shield Agent"
    environment: str = "dev"
    database_url: str = "sqlite+aiosqlite:///./culture_shield.db"
    hash_salt: str = Field(min_length=16, default="change-me-to-a-long-random-secret")
    alert_recipient_email: str = "ceo@example.com"
    min_events_for_briefing: int = 10
    psychological_safety_drop_threshold: float = 0.35
    late_night_start_hour: int = 21
    late_night_end_hour: int = 6


@lru_cache
def get_settings() -> Settings:
    """Return cached settings object."""

    return Settings()
