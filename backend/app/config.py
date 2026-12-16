from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore")

    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    redis_url: str = "redis://localhost:6379/0"
    database_url: str = "postgresql+psycopg://breakwatch:breakwatch@localhost:5432/breakwatch"
    github_token: str | None = None
    request_timeout_seconds: float = 10


settings = Settings()
