from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MEDFLOW_", env_file=ROOT / ".env", extra="ignore")

    environment: str = "production"
    database_url: str
    owner_database_url: str | None = None  # migrations and CLI only
    cookie_secure: bool = True
    session_hours: int = 12
    session_idle_minutes: int = 120
    login_max_failures: int = 5
    login_max_failures_per_ip: int = 30
    login_window_minutes: int = 15
    demo: bool = False  # public demo clinic, see services/demo.py
    static_dir: str | None = None  # built frontend; set in the single-service image
    login_max_failures_per_email: int = 20

    @field_validator("database_url", "owner_database_url")
    @classmethod
    def use_psycopg(cls, url: str | None) -> str | None:
        if url and url.startswith(("postgres://", "postgresql://")):
            return "postgresql+psycopg://" + url.split("://", 1)[1]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
