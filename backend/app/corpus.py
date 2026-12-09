"""Per-run source collection and deduplication."""

from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import HttpUrl

from app.models.source import Source, SourceReference
from app.search.base import NormalizedResult


@dataclass(frozen=True)
class Discovery:
    """A search result as observed for a particular provider and query."""

    url: HttpUrl
    provider: str
    query: str
    title: str
    snippet: str | None


@dataclass(frozen=True)
class CorpusDocument:
    """A unique body of retrieved text and the sources that supplied it."""

    fingerprint: str
    text: str
    sources: tuple[SourceReference, ...]


def _web_url(value: str | HttpUrl) -> HttpUrl:
    try:
        url = value if isinstance(value, HttpUrl) else HttpUrl(value)
    except ValueError:
        raise ValueError("Expected a valid HTTP or HTTPS source URL.") from None
    if url.username is not None or url.password is not None:
        raise ValueError("Source URLs must not contain credentials.")
    return url


def _url_key(url: HttpUrl) -> str:
    # HttpUrl normalizes the host and default port. Fragments do not affect
    # HTTP retrieval. Preserve paths and query strings that may select content.
    value = str(url).partition("#")[0]
    parts = urlsplit(value)
    if parts.hostname == "docs.python.org" and parts.path.startswith("/3/"):
        query = [(key, item) for key, item in parse_qsl(parts.query, keep_blank_values=True)
                 if key.casefold() != "highlight"]
        value = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query, doseq=True), ""))
    return value


def _source_id(key: str) -> str:
    return f"src_{sha256(key.encode('utf-8')).hexdigest()}"


def _fingerprint(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    return sha256(normalized.encode("utf-8")).hexdigest()


class ResearchCorpus:
    """Collect sources in memory for a single research run."""

    def __init__(self) -> None:
        self._discoveries: dict[str, dict[Discovery, None]] = {}
        self._retrieved: dict[str, Source] = {}
        self._redirects: dict[str, str] = {}

    def add_search_result(self, result: NormalizedResult, *, query: str) -> Source:
        """Record a discovery while keeping previous provider and query observations."""
        url = _web_url(result["url"])
        key = _url_key(url)
        discovery = Discovery(
            url=url,
            provider=result["provider"],
            query=query,
            title=result["title"],
            snippet=result.get("snippet"),
        )
        # Validate the candidate before mutating the corpus.
        candidate = self._candidate(key, discovery)
        existing = self._get(key)
        observations = self._discoveries.setdefault(key, {})
        observations.setdefault(discovery, None)
        return existing if existing is not None else candidate

    def add_source(self, source: Source, *, requested_url: str | HttpUrl | None = None) -> Source:
        """Record a successful retrieval and an observed requested-to-final URL mapping."""
        if not source.extracted_text or not source.extracted_text.strip():
            raise ValueError("A retrieved source must contain extracted text.")
        key = _url_key(_web_url(source.url))
        requested_key = _url_key(_web_url(requested_url)) if requested_url is not None else key
        stored = source.model_copy(update={"source_id": _source_id(key)}, deep=True)
        self._retrieved[key] = stored
        self._redirects.pop(key, None)
        if requested_key != key:
            self._redirects[requested_key] = key
        return stored.model_copy(deep=True)

    def get(self, url: str | HttpUrl) -> Source | None:
        """Find a source by its original or observed redirect URL."""
        return self._get(_url_key(_web_url(url)))

    def sources(self) -> tuple[Source, ...]:
        """Return retrieved sources and discovered URLs awaiting retrieval."""
        sources = [source.model_copy(deep=True) for source in self._retrieved.values()]
        for key, observations in self._discoveries.items():
            if key not in self._retrieved and key not in self._redirects:
                sources.append(self._candidate(key, next(iter(observations))))
        return tuple(sources)

    def discoveries(self, url: str | HttpUrl) -> tuple[Discovery, ...]:
        """Return search observations for a URL and its observed aliases."""
        key = _url_key(_web_url(url))
        final = self._redirects.get(key, key)
        return tuple(
            discovery
            for observed, observations in self._discoveries.items()
            if self._redirects.get(observed, observed) == final
            for discovery in observations
        )

    def documents(self) -> tuple[CorpusDocument, ...]:
        """Return each unique retrieved body with every source that supplied it."""
        bodies: dict[str, str] = {}
        origins: dict[str, list[SourceReference]] = {}
        for source in self._retrieved.values():
            text = source.extracted_text
            if text is None:
                continue
            fingerprint = _fingerprint(text)
            bodies.setdefault(fingerprint, text)
            origins.setdefault(fingerprint, []).append(
                SourceReference(url=source.url, source_id=source.source_id)
            )
        return tuple(
            CorpusDocument(fingerprint, text, tuple(origins[fingerprint]))
            for fingerprint, text in bodies.items()
        )

    def _get(self, key: str) -> Source | None:
        source = self._retrieved.get(self._redirects.get(key, key))
        if source is not None:
            return source.model_copy(deep=True)
        observations = self._discoveries.get(key)
        return self._candidate(key, next(iter(observations))) if observations else None

    @staticmethod
    def _candidate(key: str, observation: Discovery) -> Source:
        return Source(
            url=observation.url,
            source_id=_source_id(key),
            title=observation.title,
            snippet=observation.snippet,
        )
