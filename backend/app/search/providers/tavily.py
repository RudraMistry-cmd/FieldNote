from __future__ import annotations

from typing import Any

import httpx2
from pydantic import SecretStr

from app.core.config import Settings
from app.search.base import NormalizedResult, SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import register

TAVILY_API_URL = "https://api.tavily.com/search"
TAVILY_MAX_RESULTS = 20


class TavilyError(SearchProviderError):
    """Base error for Tavily provider failures."""


class TavilyConfigurationError(TavilyError):
    """Raised when Tavily is selected without an API key."""


class TavilyTimeoutError(TavilyError):
    """Raised when the Tavily request times out."""


class TavilyConnectionError(TavilyError):
    """Raised when the Tavily request cannot connect."""


class TavilyHTTPError(TavilyError):
    """Raised for non-successful Tavily HTTP responses."""

    def __init__(self, message: str, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(message)


class TavilyAuthenticationError(TavilyHTTPError):
    """Raised when Tavily rejects the API key."""


class TavilyRateLimitError(TavilyHTTPError):
    """Raised when Tavily rate limits the request."""


class TavilyServerError(TavilyHTTPError):
    """Raised when Tavily returns a server error."""


class TavilyResponseError(TavilyError):
    """Raised when Tavily returns malformed JSON or result data."""


@register("tavily")
class TavilyProvider(SearchProvider):
    """Tavily Search API adapter.

    Uses the documented ``POST https://api.tavily.com/search`` endpoint with a
    bearer token and a JSON request body.
    """

    def __init__(
        self,
        api_key: str | SecretStr | None = None,
        timeout: float = 10.0,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._api_key = SecretStr(api_key) if isinstance(api_key, str) else api_key
        self.timeout = timeout
        self.transport = transport

    @classmethod
    def from_settings(cls, settings: Settings) -> TavilyProvider:
        return cls(api_key=settings.tavily_api_key)

    def __repr__(self) -> str:
        return f"TavilyProvider(api_key={self._api_key!r}, timeout={self.timeout!r})"

    def search(self, request: SearchRequest) -> list[NormalizedResult]:
        api_key = self._get_api_key()
        payload = {
            "query": request.query,
            "max_results": min(request.limit, TAVILY_MAX_RESULTS),
            "search_depth": "basic",
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx2.Client(timeout=min(self.timeout, request.timeout_seconds or self.timeout), transport=self.transport) as client:
                response = client.post(TAVILY_API_URL, headers=headers, json=payload)
        except httpx2.TimeoutException:
            raise TavilyTimeoutError("Tavily request timed out.") from None
        except httpx2.RequestError:
            raise TavilyConnectionError(
                "Tavily request failed due to a connection error."
            ) from None

        self._raise_for_status(response)

        try:
            data = response.json()
        except ValueError:
            raise TavilyResponseError("Tavily returned malformed JSON.") from None

        return self._normalize(data)

    def _get_api_key(self) -> str:
        if self._api_key is None:
            raise TavilyConfigurationError(
                "Tavily API key is not configured. Set TAVILY_API_KEY in the "
                "project-root .env file."
            )

        api_key = self._api_key.get_secret_value().strip()
        if not api_key:
            raise TavilyConfigurationError(
                "Tavily API key is not configured. Set TAVILY_API_KEY in the "
                "project-root .env file."
            )
        return api_key

    def _raise_for_status(self, response: httpx2.Response) -> None:
        status_code = response.status_code
        if 200 <= status_code < 300:
            return
        if status_code == 429:
            raise TavilyRateLimitError(
                "Tavily rate limit exceeded (HTTP 429).",
                status_code=status_code,
            ) from None
        if status_code in (401, 403):
            raise TavilyAuthenticationError(
                f"Tavily authentication failed (HTTP {status_code}). "
                "Check TAVILY_API_KEY.",
                status_code=status_code,
            ) from None
        if status_code >= 500:
            raise TavilyServerError(
                f"Tavily server error (HTTP {status_code}).",
                status_code=status_code,
            ) from None
        raise TavilyHTTPError(
            f"Tavily request failed (HTTP {status_code}).",
            status_code=status_code,
        ) from None

    def _normalize(self, data: Any) -> list[NormalizedResult]:
        if not isinstance(data, dict):
            raise TavilyResponseError("Tavily returned an unexpected response shape.")

        results = data.get("results")
        if not isinstance(results, list):
            raise TavilyResponseError("Tavily response is missing a results list.")

        normalized: list[NormalizedResult] = []
        for entry in results:
            if not isinstance(entry, dict):
                raise TavilyResponseError("Tavily returned a malformed result entry.")

            title_raw = entry.get("title")
            url_raw = entry.get("url")
            if not isinstance(title_raw, str) or not title_raw.strip():
                raise TavilyResponseError("Tavily returned a malformed result entry.")
            if not isinstance(url_raw, str) or not url_raw.strip():
                raise TavilyResponseError("Tavily returned a malformed result entry.")

            content_raw = entry.get("content")
            if content_raw is not None and not isinstance(content_raw, str):
                raise TavilyResponseError("Tavily returned a malformed result entry.")

            result: NormalizedResult = {
                "title": title_raw.strip(),
                "url": url_raw.strip(),
                "provider": "tavily",
            }
            if content_raw and content_raw.strip():
                result["snippet"] = content_raw.strip()

            normalized.append(result)

        return normalized
