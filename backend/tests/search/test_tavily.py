from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.search.base import SearchRequest
from app.search.providers.first_provider import FirstProvider
from app.search.providers.tavily import (
    TavilyAuthenticationError,
    TavilyConfigurationError,
    TavilyConnectionError,
    TavilyHTTPError,
    TavilyProvider,
    TavilyRateLimitError,
    TavilyResponseError,
    TavilyServerError,
    TavilyTimeoutError,
)
from app.search.registry import available_providers, get_configured_provider, get_provider

DUMMY_KEY = "tvly-test-secret-key-123"


@pytest.fixture(autouse=True)
def clear_search_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("TAVILY_API_KEY", "WRA_TAVILY_API_KEY", "WRA_SEARCH_PROVIDER"):
        monkeypatch.delenv(name, raising=False)


def _provider(handler, api_key: str | None = DUMMY_KEY) -> TavilyProvider:
    return TavilyProvider(
        api_key=api_key,
        timeout=1.0,
        transport=httpx2.MockTransport(handler),
    )


def test_tavily_normalizes_multiple_results() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://api.tavily.com/search"
        assert request.headers["authorization"] == f"Bearer {DUMMY_KEY}"
        payload = json.loads(request.content)
        assert payload == {
            "query": "Local AI",
            "max_results": 2,
            "search_depth": "basic",
        }
        return httpx2.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Local AI",
                        "url": "https://example.com/local-ai",
                        "content": "Local models run on device.",
                    },
                    {
                        "title": "Cloud AI",
                        "url": "https://example.com/cloud-ai",
                    },
                ]
            },
        )

    results = _provider(handler).search(SearchRequest(query="Local AI", limit=2))

    assert results == [
        {
            "title": "Local AI",
            "url": "https://example.com/local-ai",
            "provider": "tavily",
            "snippet": "Local models run on device.",
        },
        {
            "title": "Cloud AI",
            "url": "https://example.com/cloud-ai",
            "provider": "tavily",
        },
    ]


def test_tavily_clamps_results_to_documented_maximum() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        payload = json.loads(request.content)
        assert payload["max_results"] == 20
        return httpx2.Response(200, json={"results": []})

    assert _provider(handler).search(SearchRequest(query="test", limit=50)) == []


def test_tavily_empty_results_are_valid() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"results": []})

    assert _provider(handler).search(SearchRequest(query="nothing")) == []


def test_tavily_missing_key_is_actionable_and_sanitized() -> None:
    provider = TavilyProvider(api_key=None)

    with pytest.raises(TavilyConfigurationError) as exc_info:
        provider.search(SearchRequest(query="test"))

    message = str(exc_info.value)
    assert "TAVILY_API_KEY" in message
    assert DUMMY_KEY not in message
    assert DUMMY_KEY not in repr(provider)


def test_tavily_rejects_invalid_query_and_limit() -> None:
    with pytest.raises(ValidationError):
        SearchRequest(query="   ")

    with pytest.raises(ValidationError):
        SearchRequest(query="test", limit=0)

    with pytest.raises(ValidationError):
        SearchRequest(query="test", limit=101)


@pytest.mark.parametrize("status_code", [401, 403])
def test_tavily_authentication_errors_are_sanitized(status_code: int) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status_code, text=f"echo {DUMMY_KEY}")

    with pytest.raises(TavilyAuthenticationError) as exc_info:
        _provider(handler).search(SearchRequest(query="test"))

    rendered = f"{exc_info.value!r} {exc_info.value}"
    assert str(status_code) in str(exc_info.value)
    assert DUMMY_KEY not in rendered


def test_tavily_rate_limit_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(429, text=f"echo {DUMMY_KEY}")

    with pytest.raises(TavilyRateLimitError) as exc_info:
        _provider(handler).search(SearchRequest(query="test"))

    assert DUMMY_KEY not in str(exc_info.value)


@pytest.mark.parametrize("status_code", [500, 503])
def test_tavily_server_errors_are_explicit(status_code: int) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status_code, text="server failure")

    with pytest.raises(TavilyServerError) as exc_info:
        _provider(handler).search(SearchRequest(query="test"))

    assert exc_info.value.status_code == status_code


def test_tavily_other_http_error_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, text="bad request")

    with pytest.raises(TavilyHTTPError) as exc_info:
        _provider(handler).search(SearchRequest(query="test"))

    assert exc_info.value.status_code == 400


def test_tavily_timeout_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.TimeoutException("timed out")

    with pytest.raises(TavilyTimeoutError):
        _provider(handler).search(SearchRequest(query="test"))


def test_tavily_connection_error_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection failed")

    with pytest.raises(TavilyConnectionError):
        _provider(handler).search(SearchRequest(query="test"))


def test_tavily_malformed_json_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text="not-json")

    with pytest.raises(TavilyResponseError, match="malformed JSON"):
        _provider(handler).search(SearchRequest(query="test"))


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"results": "not-a-list"},
        {"results": [{"title": "Missing URL"}]},
        {"results": [{"url": "https://example.com"}]},
        {"results": ["not-an-object"]},
    ],
)
def test_tavily_malformed_results_are_explicit(payload: dict[str, Any]) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=payload)

    with pytest.raises(TavilyResponseError):
        _provider(handler).search(SearchRequest(query="test"))


def test_tavily_repr_redacts_key() -> None:
    assert DUMMY_KEY not in repr(TavilyProvider(api_key=DUMMY_KEY))


def test_registry_resolves_both_providers() -> None:
    assert get_provider("tavily") is TavilyProvider
    assert get_provider("duckduckgo") is FirstProvider
    assert available_providers() == ["auto", "duckduckgo", "searxng", "tavily"]


def test_settings_loads_unprefixed_tavily_key_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", DUMMY_KEY)

    settings = Settings(_env_file=None)

    assert settings.tavily_api_key is not None
    assert settings.tavily_api_key.get_secret_value() == DUMMY_KEY


def test_settings_loads_unprefixed_tavily_key_from_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"TAVILY_API_KEY={DUMMY_KEY}\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.tavily_api_key is not None
    assert settings.tavily_api_key.get_secret_value() == DUMMY_KEY


def test_configured_provider_selects_tavily_and_passes_key() -> None:
    settings = Settings(
        _env_file=None,
        search_provider="tavily",
        tavily_api_key=SecretStr(DUMMY_KEY),
    )

    provider = get_configured_provider(settings)

    assert isinstance(provider, TavilyProvider)
    assert repr(provider) == (
        "TavilyProvider(api_key=SecretStr('**********'), timeout=10.0)"
    )


def test_configured_provider_defaults_to_duckduckgo() -> None:
    settings = Settings(_env_file=None, search_provider=None)

    provider = get_configured_provider(settings)

    assert isinstance(provider, FirstProvider)


def test_configured_tavily_without_key_fails_on_search() -> None:
    settings = Settings(_env_file=None, search_provider="tavily")

    provider = get_configured_provider(settings)

    with pytest.raises(TavilyConfigurationError):
        provider.search(SearchRequest(query="test"))
