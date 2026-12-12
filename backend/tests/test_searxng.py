import json
from unittest.mock import patch

import httpx2
import pytest
from pydantic import HttpUrl

from app.core.config import Settings
from app.search.base import SearchProvider, SearchProviderError, SearchRequest
from app.search.providers.fallback import FallbackSearchProvider
from app.search.providers.searxng import (
    SearXNGConfigurationError,
    SearXNGConnectionError,
    SearXNGHTTPError,
    SearXNGProvider,
    SearXNGResponseError,
    SearXNGTimeoutError,
)
from app.search.registry import available_providers, get_configured_provider
from app.source_authority import primary_documentation_domain, rank_search_results, source_authority_score
from app.web.fetch import WebpageFetcher


def test_searxng_provider_registered_and_normalizes_results():
    assert "searxng" in available_providers()
    assert "auto" in available_providers()

    def handler(req):
        assert req.url.path == "/search"
        assert req.url.params["q"] == "python contextvars"
        assert req.url.params["format"] == "json"
        assert req.url.params["language"] == "en"
        return httpx2.Response(200, json={
            "results": [
                {
                    "title": "contextvars — Python Docs",
                    "url": "https://docs.python.org/3/library/contextvars.html",
                    "content": "Context variables propagate across asyncio tasks.",
                },
                {
                    "title": "",
                    "url": "https://example.org/notes",
                },
            ]
        })

    provider = SearXNGProvider(base_url="http://127.0.0.1:8080", transport=httpx2.MockTransport(handler))
    results = provider.search(SearchRequest(query="python contextvars", limit=5))
    assert len(results) == 2
    assert results[0]["provider"] == "searxng"
    assert results[0]["title"] == "contextvars — Python Docs"
    assert results[0]["snippet"] == "Context variables propagate across asyncio tasks."
    assert results[1]["title"] == "https://example.org/notes"


@pytest.mark.parametrize(("status", "expected_fragment"), [
    (403, "HTTP 403"),
    (429, "HTTP 429"),
    (502, "HTTP 502"),
])
def test_searxng_http_errors(status, expected_fragment):
    transport = httpx2.MockTransport(lambda _req: httpx2.Response(status, text="error"))
    provider = SearXNGProvider(transport=transport)
    with pytest.raises(SearXNGHTTPError, match=expected_fragment):
        provider.search(SearchRequest(query="sqlite wal"))


def test_searxng_timeout_connection_and_malformed_json():
    def timeout_handler(_req):
        raise httpx2.ReadTimeout("timed out")

    with pytest.raises(SearXNGTimeoutError):
        SearXNGProvider(transport=httpx2.MockTransport(timeout_handler)).search(SearchRequest(query="test"))

    def conn_handler(_req):
        raise httpx2.ConnectError("connection refused")

    with pytest.raises(SearXNGConnectionError, match="docker compose up -d searxng"):
        SearXNGProvider(transport=httpx2.MockTransport(conn_handler)).search(SearchRequest(query="test"))

    bad_json = httpx2.MockTransport(lambda _req: httpx2.Response(200, text="{not json"))
    with pytest.raises(SearXNGResponseError):
        SearXNGProvider(transport=bad_json).search(SearchRequest(query="test"))

    with pytest.raises(SearXNGConfigurationError):
        SearXNGProvider(base_url="http://user:pass@127.0.0.1:8080")
    with pytest.raises(SearXNGConfigurationError):
        SearXNGProvider(base_url="http://127.0.0.1:8080/?token=private")


def test_fallback_provider_chains_on_error_or_empty():
    class FailingProvider(SearchProvider):
        def search(self, request):
            raise SearchProviderError("rate limited")

    class EmptyProvider(SearchProvider):
        def search(self, request):
            return []

    class WorkingProvider(SearchProvider):
        def search(self, request):
            return [{"title": "Official Docs", "url": "https://docs.python.org/3/", "provider": "searxng"}]

    fallback = FallbackSearchProvider([FailingProvider(), EmptyProvider(), WorkingProvider()])
    results = fallback.search(SearchRequest(query="python"))
    assert len(results) == 1
    assert results[0]["provider"] == "searxng"

    settings = Settings(
        _env_file=None,
        search_provider="auto",
        searxng_url=HttpUrl("http://127.0.0.1:8080"),
    )
    configured = get_configured_provider(settings)
    assert isinstance(configured, FallbackSearchProvider)
    assert any(isinstance(item, SearXNGProvider) for item in configured.providers)


def test_source_authority_boosts_official_docs():
    assert primary_documentation_domain("python") == "docs.python.org"
    assert source_authority_score("https://docs.python.org/3/library/asyncio.html", "python") > source_authority_score(
        "https://random-blog.example/asyncio"
    )
    assert source_authority_score("https://www.w3.org/TR/WCAG22/") > source_authority_score("https://seo-site.example/")


def test_result_ranking_uses_relevance_before_authority_and_stable_order_for_ties():
    results = [
        {"title": "Python Documentation", "snippet": "Unrelated release history", "url": "https://docs.python.org/"},
        {"title": "Python asyncio task context propagation", "snippet": "create_task copies the current context", "url": "https://example.com/asyncio"},
        {"title": "Python asyncio task context propagation", "snippet": "create_task copies the current context", "url": "https://docs.python.org/3/library/asyncio-task.html"},
    ]
    ranked = rank_search_results("asyncio task context propagation", results, "python")
    assert ranked[0] is results[2]
    assert ranked[1] is results[1]
    assert ranked[2] is results[0]
