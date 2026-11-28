"""Provider-neutral text generation configured by the operator."""

import httpx2
from pydantic import HttpUrl, ValidationError

from app.core.config import Settings
from app.core.model_preferences import load_model_settings
from app.llm.base import (
    ModelMessage,
    ModelProvider,
    ModelProviderError,
    ModelRequest,
    ModelResponse,
    ModelUsage,
)
from app.llm.chat import AnthropicProvider, ChatCompletionProvider, GoogleProvider

_OLLAMA_DEFAULT = HttpUrl("http://127.0.0.1:11434/v1")

__all__ = [
    "ModelMessage", "ModelProvider", "ModelProviderError", "ModelRequest",
    "ModelResponse", "ModelUsage", "get_configured_model_provider",
]


def get_configured_model_provider(
    settings: Settings | None = None,
    *,
    transport: httpx2.BaseTransport | None = None,
) -> ModelProvider:
    """Build the selected provider without making a network request."""
    if settings is None:
        try:
            settings = load_model_settings()
        except (OSError, ValidationError):
            raise ModelProviderError(
                "configuration", "Could not load application settings. Check the environment and project .env."
            ) from None
    provider = settings.model_provider
    if provider is None:
        raise ModelProviderError(
            "configuration", "Set WRA_MODEL_PROVIDER to a supported provider (ollama, openai, anthropic, google, or openai-compatible)."
        )
    model = (settings.model_name or "").strip()
    if not model:
        raise ModelProviderError("configuration", "Set WRA_MODEL_NAME to the selected model name or tag.")

    if provider == "ollama":
        endpoint = settings.local_model_endpoint or _OLLAMA_DEFAULT
        if not (endpoint.path or "").rstrip("/").endswith("/v1"):
            endpoint = HttpUrl(f"{str(endpoint).rstrip('/')}/v1")
        return ChatCompletionProvider(
            provider=provider, endpoint=endpoint,
            model=model, timeout=settings.model_timeout_seconds, limit_field="max_tokens",
            transport=transport,
        )

    endpoint = settings.cloud_model_endpoint
    if endpoint is None and provider in {"openai", "anthropic", "google"}:
        endpoint = HttpUrl({
            "openai": "https://api.openai.com/v1",
            "anthropic": "https://api.anthropic.com/v1",
            "google": "https://generativelanguage.googleapis.com",
        }[provider])
    if endpoint is None or endpoint.scheme != "https":
        raise ModelProviderError(
            "configuration", "Set WRA_CLOUD_MODEL_ENDPOINT to an HTTPS API base URL."
        )
    key = settings.cloud_model_api_key
    token = key.get_secret_value() if key is not None else ""
    if not token or not token.isascii() or not token.isprintable() or any(char.isspace() for char in token):
        raise ModelProviderError("configuration", "Set WRA_CLOUD_MODEL_API_KEY to a valid bearer token.")

    if provider == "anthropic":
        return AnthropicProvider(endpoint=endpoint, model=model, timeout=settings.model_timeout_seconds, api_key=key, transport=transport)
    if provider == "google":
        return GoogleProvider(endpoint=endpoint, model=model, timeout=settings.model_timeout_seconds, api_key=key, transport=transport)
    return ChatCompletionProvider(
        provider=provider, endpoint=endpoint, model=model, timeout=settings.model_timeout_seconds,
        limit_field="max_completion_tokens", api_key=key, transport=transport,
    )
