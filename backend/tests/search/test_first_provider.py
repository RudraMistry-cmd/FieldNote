from __future__ import annotations

import httpx2
import pytest

from app.search.base import SearchRequest
from app.search.providers.first_provider import (
    DuckDuckGoConnectionError,
    DuckDuckGoError,
    DuckDuckGoRateLimitError,
    FirstProvider,
)


def _provider(handler) -> FirstProvider:
    return FirstProvider(
        timeout=1.0,
        transport=httpx2.MockTransport(handler),
    )


def test_duckduckgo_normalizes_abstract_result() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "GET"
        assert request.url.params["q"] == "Local AI"
        return httpx2.Response(
            200,
            json={
                "Heading": "Local AI",
                "Abstract": "Local AI runs on device.",
                "AbstractURL": "https://example.com/local-ai",
            },
        )

    results = _provider(handler).search(SearchRequest(query="Local AI"))

    assert results == [
        {
            "title": "Local AI",
            "url": "https://example.com/local-ai",
            "provider": "duckduckgo",
            "snippet": "Local AI runs on device.",
        }
    ]


def test_duckduckgo_falls_back_to_related_topic() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            json={
                "Abstract": "",
                "AbstractURL": "",
                "RelatedTopics": [
                    {
                        "Text": "A related topic",
                        "FirstURL": "https://example.com/topic",
                    }
                ],
            },
        )

    results = _provider(handler).search(SearchRequest(query="topic"))

    assert results == [
        {
            "title": "A related topic",
            "url": "https://example.com/topic",
            "provider": "duckduckgo",
            "snippet": "A related topic",
        }
    ]


def test_duckduckgo_returns_empty_list_for_empty_response() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"Abstract": "", "RelatedTopics": []})

    results = _provider(handler).search(SearchRequest(query="nothing"))

    assert results == []


def test_duckduckgo_rate_limit_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(429, text="slow down")

    with pytest.raises(DuckDuckGoRateLimitError):
        _provider(handler).search(SearchRequest(query="test"))


def test_duckduckgo_http_error_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(503, text="unavailable")

    with pytest.raises(DuckDuckGoError) as exc_info:
        _provider(handler).search(SearchRequest(query="test"))

    assert exc_info.value.status_code == 503


def test_duckduckgo_timeout_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.TimeoutException("timed out")

    with pytest.raises(DuckDuckGoConnectionError):
        _provider(handler).search(SearchRequest(query="test"))


def test_duckduckgo_connection_error_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection failed")

    with pytest.raises(DuckDuckGoConnectionError):
        _provider(handler).search(SearchRequest(query="test"))


def test_duckduckgo_malformed_json_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text="not-json")

    with pytest.raises(DuckDuckGoError, match="malformed JSON"):
        _provider(handler).search(SearchRequest(query="test"))


def test_duckduckgo_unexpected_shape_is_explicit() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=["unexpected"])

    with pytest.raises(DuckDuckGoError, match="unexpected response shape"):
        _provider(handler).search(SearchRequest(query="test"))
