from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://divtracker:divtracker@localhost:5432/divtracker"
    market_provider: str = "demo"
    quote_refresh_minutes: int = 60
    history_refresh_minutes: int = 1440
    # Built SPA to serve at `/`. Unset in development, where Vite serves the frontend.
    web_dist_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
