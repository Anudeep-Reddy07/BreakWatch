from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    github_token: str | None = None
    request_timeout_seconds: float = 10


settings = Settings()
