from __future__ import annotations

from collections.abc import Sequence

from app.core.config import Settings
from app.search.base import NormalizedResult, SearchProvider, SearchProviderError, SearchRequest
from app.search.providers.first_provider import DuckDuckGoProvider
from app.search.providers.searxng import SearXNGProvider
from app.search.providers.tavily import TavilyProvider
from app.search.registry import register


@register("auto")
class FallbackSearchProvider(SearchProvider):
    """Try configured search providers in order and fall back on errors or empty hits."""

    def __init__(self, providers: Sequence[SearchProvider]) -> None:
        if not providers:
            raise ValueError("FallbackSearchProvider requires at least one provider.")
        self.providers = tuple(providers)

    @classmethod
    def from_settings(cls, settings: Settings) -> FallbackSearchProvider:
        chain: list[SearchProvider] = []
        if settings.tavily_api_key and settings.tavily_api_key.get_secret_value().strip():
            chain.append(TavilyProvider.from_settings(settings))
        if settings.searxng_url:
            chain.append(SearXNGProvider.from_settings(settings))
        chain.append(DuckDuckGoProvider.from_settings(settings))
        return cls(chain)

    def search(self, request: SearchRequest) -> list[NormalizedResult]:
        last_error: SearchProviderError | None = None
        for provider in self.providers:
            try:
                results = provider.search(request)
            except SearchProviderError as error:
                last_error = error
                continue
            if results:
                return results
        if last_error is not None:
            raise last_error
        return []
