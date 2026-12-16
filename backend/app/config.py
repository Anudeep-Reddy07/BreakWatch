from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379/0"
    database_url: str = "postgresql+psycopg://breakwatch:breakwatch@localhost:5432/breakwatch"
    github_token: str | None = None
    request_timeout_seconds: float = 10


settings = Settings()
