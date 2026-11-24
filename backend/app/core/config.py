"""Application settings, loaded from environment variables and the .env file.

pydantic-settings reads each field below from an environment variable with the
same name (case-insensitive). Example: DATABASE_URL -> database_url.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # The .env file is looked up in the folder you start uvicorn from (backend/).
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "DepGuard"
    app_version: str = "0.1.0"
    environment: str = "development"

    # SQLAlchemy URL. "postgresql+psycopg" selects the psycopg 3 driver.
    database_url: str = "postgresql+psycopg://depguard:change_me@localhost:5432/depguard"

    # Comma-separated list of origins allowed to call the API from a browser.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional GitHub token (raises the GitHub API rate limit). Never log this.
    github_token: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Create the Settings object once and reuse it everywhere."""
    return Settings()