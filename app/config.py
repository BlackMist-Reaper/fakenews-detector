"""Application configuration loaded from environment variables.

All external providers are optional. When their keys are absent the service still
runs, degrading to heuristic-only analysis so it is useful out of the box.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Fake News Verifier"
    environment: str = "development"

    # Networking / extraction
    http_timeout_seconds: float = 10.0
    user_agent: str = "FakeNewsVerifier/0.1 (+https://github.com/)"
    max_content_chars: int = 20000

    # LLM provider (optional)
    llm_provider: Literal["openai", "anthropic", "none"] = "none"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-3-5-sonnet-latest"

    # Fact-check provider (optional)
    google_factcheck_api_key: str | None = None

    @property
    def llm_enabled(self) -> bool:
        if self.llm_provider == "openai":
            return bool(self.openai_api_key)
        if self.llm_provider == "anthropic":
            return bool(self.anthropic_api_key)
        return False

    @property
    def factcheck_enabled(self) -> bool:
        return bool(self.google_factcheck_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
