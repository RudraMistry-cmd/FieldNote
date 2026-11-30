from __future__ import annotations

import logging

import httpx2

from app.search.base import NormalizedResult, SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import register

logger = logging.getLogger(__name__)

DUCKDUCKGO_API_URL = "https://api.duckduckgo.com/"


class DuckDuckGoError(SearchProviderError):
    """Base error for DuckDuckGo provider failures."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class DuckDuckGoRateLimitError(DuckDuckGoError):
    """Raised when the provider returns a rate-limit response."""


class DuckDuckGoConnectionError(DuckDuckGoError):
    """Raised when a connection or timeout occurs."""


@register("duckduckgo")
class FirstProvider(SearchProvider):
    """DuckDuckGo instant-answer search adapter.

    No API key is required. The provider is intentionally limited to the
    documented instant-answer JSON endpoint rather than scraping result pages.
    """

    def __init__(
        self,
        timeout: float = 10.0,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self.timeout = timeout
        self.transport = transport

    def search(self, request: SearchRequest) -> list[NormalizedResult]:
        with httpx2.Client(timeout=min(self.timeout, request.timeout_seconds or self.timeout), transport=self.transport) as client:
            try:
                response = client.get(
                    DUCKDUCKGO_API_URL,
                    params={
                        "q": request.query,
                        "format": "json",
                        "no_redirect": 1,
                    },
                )
            except httpx2.TimeoutException:
                raise DuckDuckGoConnectionError(
                    "DuckDuckGo request timed out."
                ) from None
            except httpx2.RequestError:
                raise DuckDuckGoConnectionError(
                    "DuckDuckGo request failed due to a connection error."
                ) from None

        self._raise_for_status(response)

        try:
            data = response.json()
        except ValueError:
            raise DuckDuckGoError("DuckDuckGo returned malformed JSON.") from None

        if not isinstance(data, dict):
            raise DuckDuckGoError("DuckDuckGo returned an unexpected response shape.")

        return self._normalize(data, request.query)

    def _raise_for_status(self, response: httpx2.Response) -> None:
        status_code = response.status_code
        if 200 <= status_code < 300:
            return
        if status_code == 429:
            raise DuckDuckGoRateLimitError(
                "DuckDuckGo rate limit exceeded.",
                status_code=status_code,
            ) from None
        raise DuckDuckGoError(
            f"DuckDuckGo returned HTTP {status_code}.",
            status_code=status_code,
        ) from None

    def _normalize(self, data: dict, query: str) -> list[NormalizedResult]:
        abstract_raw = data.get("Abstract")
        abstract = abstract_raw.strip() if isinstance(abstract_raw, str) else ""
        url_raw = data.get("AbstractURL")
        url = url_raw.strip() if isinstance(url_raw, str) else ""
        heading_raw = data.get("Heading")
        heading = heading_raw.strip() if isinstance(heading_raw, str) else ""

        if abstract and url:
            result: NormalizedResult = {
                "title": heading or abstract or query,
                "url": url,
                "provider": "duckduckgo",
                "snippet": abstract,
            }
            return [result]

        topics = data.get("RelatedTopics")
        if isinstance(topics, list):
            for topic in topics:
                if not isinstance(topic, dict):
                    continue
                text_raw = topic.get("Text")
                topic_url_raw = topic.get("FirstURL")
                text = text_raw.strip() if isinstance(text_raw, str) else ""
                topic_url = topic_url_raw.strip() if isinstance(topic_url_raw, str) else ""
                if text and topic_url:
                    return [
                        {
                            "title": text,
                            "url": topic_url,
                            "provider": "duckduckgo",
                            "snippet": text,
                        }
                    ]

        return []


DuckDuckGoProvider = FirstProvider
