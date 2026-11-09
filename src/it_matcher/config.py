from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_DATABASE_URL = "postgresql+asyncpg://it_matcher:it_matcher@localhost:5433/it_matcher"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: SecretStr
    database_url: str = _DEFAULT_DATABASE_URL
    log_level: str = "INFO"
    default_language: str = "ru"


@lru_cache
def get_settings() -> Settings:
    return Settings()
