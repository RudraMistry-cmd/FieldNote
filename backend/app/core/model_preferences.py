"""Store model preferences for the local workspace."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, StringConstraints, model_validator

from app.core.config import MODEL_PREFERENCES_FILE, ModelProviderName, Settings


class ModelPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    model_provider: ModelProviderName | None
    model_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None
    model_timeout_seconds: float = Field(gt=0, allow_inf_nan=False)
    local_model_endpoint: HttpUrl | None = None
    cloud_model_endpoint: HttpUrl | None = None
    cloud_model_api_key: SecretStr | None = None
    search_provider: Literal["duckduckgo", "tavily", "searxng", "auto"] | None = None
    searxng_url: HttpUrl | None = None
    tavily_api_key: SecretStr | None = None
    research_timeout_seconds: float = Field(default=180.0, gt=0, le=3600, allow_inf_nan=False)
    research_max_searches: int = Field(default=8, ge=1, le=32)
    research_max_follow_up_searches: int = Field(default=4, ge=0, le=16)
    research_max_page_fetches: int = Field(default=8, ge=1, le=32)
    research_retry_attempts: int = Field(default=1, ge=0, le=3)

    @model_validator(mode="after")
    def require_model_name(self) -> "ModelPreferences":
        if self.model_provider is not None and self.model_name is None:
            raise ValueError("The selected provider needs a model name.")
        return self


def load_model_settings() -> Settings:
    try:
        stored = MODEL_PREFERENCES_FILE.read_bytes()
    except FileNotFoundError:
        return Settings()
    overrides = ModelPreferences.model_validate_json(stored)
    return Settings(**overrides.model_dump(exclude_unset=True))


def save_model_preferences(preferences: ModelPreferences) -> None:
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="wb", dir=MODEL_PREFERENCES_FILE.parent, prefix=".model-settings-", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            payload = preferences.model_dump(mode="json", exclude_none=True)
            if preferences.cloud_model_api_key is not None:
                payload["cloud_model_api_key"] = preferences.cloud_model_api_key.get_secret_value()
            if preferences.tavily_api_key is not None:
                payload["tavily_api_key"] = preferences.tavily_api_key.get_secret_value()
            stream.write(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
        temporary.replace(MODEL_PREFERENCES_FILE)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
