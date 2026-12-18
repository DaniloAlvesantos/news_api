from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "BR Financial News API"
    app_version: str = "0.1.0"
    app_env: str = "development"

    database_url: str = "postgresql+asyncpg://news_api:news_api@127.0.0.1:5432/news_api"
    redis_url: str = "redis://127.0.0.1:6379/0"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"

    http_timeout_seconds: float = 15.0
    http_user_agent: str = "Mozilla/5.0 (compatible; BRFinancialNewsAPI/0.1)"


@lru_cache
def get_settings() -> Settings:
    return Settings()
