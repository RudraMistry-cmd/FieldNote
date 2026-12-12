from __future__ import annotations

from typing import Any

import httpx2
from pydantic import HttpUrl

from app.core.config import Settings
from app.search.base import NormalizedResult, SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import register

DEFAULT_SEARXNG_URL = "http://127.0.0.1:8080"
SEARXNG_MAX_RESULTS = 20


class SearXNGError(SearchProviderError):
    """Base error for SearXNG provider failures."""


class SearXNGConfigurationError(SearXNGError):
    """Raised when the SearXNG base URL is invalid."""


class SearXNGTimeoutError(SearXNGError):
    """Raised when the SearXNG request times out."""


class SearXNGConnectionError(SearXNGError):
    """Raised when the local SearXNG container cannot be reached."""


class SearXNGHTTPError(SearXNGError):
    """Raised for non-successful SearXNG HTTP responses."""

    def __init__(self, message: str, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(message)


class SearXNGResponseError(SearXNGError):
    """Raised when SearXNG returns malformed JSON or missing results."""


@register("searxng")
class SearXNGProvider(SearchProvider):
    """Local Docker SearXNG JSON search adapter.

    Queries ``GET <base_url>/search?q=...&format=json`` against a locally
    hosted SearXNG instance with no API key or monthly quota.
    """

    def __init__(
        self,
        base_url: str | HttpUrl | None = DEFAULT_SEARXNG_URL,
        timeout: float = 10.0,
        language: str = "en",
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        raw = str(base_url or DEFAULT_SEARXNG_URL).strip().rstrip("/")
        try:
            parsed = httpx2.URL(raw)
            HttpUrl(str(parsed))
        except (ValueError, httpx2.InvalidURL):
            raise SearXNGConfigurationError("WRA_SEARXNG_URL must be a valid HTTP or HTTPS base URL.") from None
        if parsed.userinfo or parsed.query or parsed.fragment:
            raise SearXNGConfigurationError("WRA_SEARXNG_URL must not include credentials, a query, or a fragment.")
        self.base_url = str(parsed).rstrip("/")
        self.timeout = timeout
        self.language = language.strip() or "en"
        self.transport = transport

    @classmethod
    def from_settings(cls, settings: Settings) -> SearXNGProvider:
        return cls(base_url=settings.searxng_url or DEFAULT_SEARXNG_URL)

    def search(self, request: SearchRequest) -> list[NormalizedResult]:
        endpoint = f"{self.base_url}/search"
        lang = (request.language or self.language).strip().lower()
        params = {
            "q": request.query,
            "format": "json",
            "language": "all" if lang == "auto" else lang,
            "pageno": 1,
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": "WebResearchAgent/0.1 (local-searxng)",
        }
        timeout = min(self.timeout, request.timeout_seconds or self.timeout)

        try:
            with httpx2.Client(timeout=timeout, transport=self.transport) as client:
                response = client.get(endpoint, params=params, headers=headers)
        except httpx2.TimeoutException:
            raise SearXNGTimeoutError("SearXNG request timed out.") from None
        except httpx2.RequestError:
            raise SearXNGConnectionError(
                "Could not connect to SearXNG. Start it with `docker compose up -d searxng`."
            ) from None

        if response.status_code == 403:
            raise SearXNGHTTPError(
                "SearXNG rejected JSON output (HTTP 403). Ensure `json` is enabled in SearXNG settings.yml.",
                status_code=403,
            )
        if response.status_code == 429:
            raise SearXNGHTTPError("SearXNG rate limit exceeded (HTTP 429).", status_code=429)
        if response.status_code >= 400:
            raise SearXNGHTTPError(
                f"SearXNG request failed (HTTP {response.status_code}).",
                status_code=response.status_code,
            )

        try:
            data = response.json()
        except ValueError:
            raise SearXNGResponseError("SearXNG returned malformed JSON.") from None

        return self._normalize(data, limit=min(request.limit, SEARXNG_MAX_RESULTS))

    def _normalize(self, data: Any, *, limit: int) -> list[NormalizedResult]:
        if not isinstance(data, dict):
            raise SearXNGResponseError("SearXNG returned an unexpected response shape.")

        results = data.get("results")
        if not isinstance(results, list):
            raise SearXNGResponseError("SearXNG response is missing a results list.")

        normalized: list[NormalizedResult] = []
        for entry in results:
            if not isinstance(entry, dict):
                raise SearXNGResponseError("SearXNG returned a malformed result entry.")

            url_raw = entry.get("url")
            title_raw = entry.get("title")
            if not isinstance(url_raw, str) or not url_raw.strip():
                continue
            title = title_raw.strip() if isinstance(title_raw, str) and title_raw.strip() else url_raw.strip()

            content_raw = entry.get("content")
            if content_raw is not None and not isinstance(content_raw, str):
                content_raw = None

            result: NormalizedResult = {
                "title": title,
                "url": url_raw.strip(),
                "provider": "searxng",
            }
            if content_raw and content_raw.strip():
                result["snippet"] = content_raw.strip()

            normalized.append(result)
            if len(normalized) >= limit:
                break

        return normalized
