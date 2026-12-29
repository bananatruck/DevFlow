"""Settings, from the environment or the .env file at the root of this repository."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    # One key is enough. With both, the other provider is asked when the first fails.
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model_fast: str = "deepseek-flash"
    deepseek_model_strong: str = "deepseek-v4-pro"
    kimi_api_key: str = ""
    kimi_base_url: str = "https://api.moonshot.ai/v1"
    kimi_model_fast: str = "kimi-k3.2-flash"
    kimi_model_strong: str = "kimi-k3.1-pro"
    primary_provider: Literal["deepseek", "kimi"] = "deepseek"

    model_timeout_seconds: int = 300
    test_timeout_seconds: int = 300
    max_repairs: int = 2

    database_url: str = f"sqlite+aiosqlite:///{ROOT / 'devflow.db'}"
    host: str = "127.0.0.1"  # no login, and it runs code: this computer only
    port: int = 8000
    web_origin: str = "http://localhost:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
