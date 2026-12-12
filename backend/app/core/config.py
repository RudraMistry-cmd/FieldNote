from enum import Enum
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"
MODEL_PREFERENCES_FILE = _ENV_FILE.with_name(".model-settings.json")
RESEARCH_JOBS_FILE = _ENV_FILE.with_name(".research-jobs.json")
ModelProviderName = Literal["ollama", "openai", "anthropic", "google", "openai-compatible"]


class Environment(str, Enum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Application settings loaded from WRA_* environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="WRA_",
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="Web Research Agent", min_length=1)
    environment: Environment = Environment.DEVELOPMENT
    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = Field(default="")
    shared_workspace: str | None = None
    shared_data_dir: Path | None = None
    shared_token: SecretStr | None = None
    search_provider: Literal["duckduckgo", "tavily", "searxng", "auto"] | None = None
    searxng_url: HttpUrl | None = None
    model_provider: ModelProviderName | None = None
    model_name: str | None = None
    model_timeout_seconds: float = Field(default=60.0, gt=0, allow_inf_nan=False)
    research_timeout_seconds: float = Field(default=180.0, gt=0, le=3600, allow_inf_nan=False)
    research_max_searches: int = Field(default=8, ge=1, le=32)
    research_max_follow_up_searches: int = Field(default=4, ge=0, le=16)
    research_max_page_fetches: int = Field(default=8, ge=1, le=32)
    research_retry_attempts: int = Field(default=1, ge=0, le=3)
    research_audit_trace: bool = False
    local_model_endpoint: HttpUrl | None = None
    cloud_model_endpoint: HttpUrl | None = None
    cloud_model_api_key: SecretStr | None = None
    tavily_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("TAVILY_API_KEY", "WRA_TAVILY_API_KEY"),
    )

    @field_validator("local_model_endpoint", "cloud_model_endpoint")
    @classmethod
    def validate_model_endpoint(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is None:
            return value
        if any(part is not None for part in (value.username, value.password, value.query, value.fragment)):
            raise ValueError("Use an API base URL without credentials, a query, or a fragment.")
        if (value.path or "").rstrip("/").endswith("/chat/completions"):
            raise ValueError("Use the API base URL without the /chat/completions path.")
        return value

    @field_validator("searxng_url")
    @classmethod
    def validate_searxng_url(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is None:
            return value
        if any(part is not None for part in (value.username, value.password, value.query, value.fragment)):
            raise ValueError("Use the SearXNG base URL without credentials, a query, or a fragment.")
        return value
