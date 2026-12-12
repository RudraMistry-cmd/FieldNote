"""Small, explicit registry of first-party documentation domains."""

from collections.abc import Sequence
from urllib.parse import urlsplit

from app.nlp import bm25_scores
from app.search.base import NormalizedResult


_PRIMARY_DOMAINS = {
    "sqlite": "sqlite.org",
    "postgresql": "postgresql.org",
    "python": "docs.python.org",
    "asyncio": "docs.python.org",
    "fastapi": "fastapi.tiangolo.com",
    "pydantic": "docs.pydantic.dev",
    "react": "react.dev",
    "typescript": "typescriptlang.org",
    "mdn": "developer.mozilla.org",
    "wcag": "w3.org",
    "w3c": "w3.org",
    "docker": "docs.docker.com",
    "kubernetes": "kubernetes.io",
    "rust": "doc.rust-lang.org",
    "go": "go.dev",
    "nodejs": "nodejs.org",
}
_PRIMARY_SEARCH_SCOPES = {
    "sqlite": "sqlite.org",
    "postgresql": "postgresql.org/docs/current",
    "asyncio.create_task": "docs.python.org/3/library/asyncio-task.html",
    "asyncio.to_thread": "docs.python.org/3/library/asyncio-task.html",
    "contextvars.context": "docs.python.org/3/library/contextvars.html",
    "python": "docs.python.org/3",
    "fastapi": "fastapi.tiangolo.com",
    "pydantic": "docs.pydantic.dev/latest",
    "react": "react.dev/reference",
    "wcag": "w3.org/TR/WCAG22",
    "docker": "docs.docker.com",
}
_HIGH_AUTHORITY_SUFFIXES = (".gov", ".edu", ".ac.uk", ".gov.uk")
_AUTHORITATIVE_HOSTS = {
    "docs.python.org", "peps.python.org", "sqlite.org", "postgresql.org",
    "datatracker.ietf.org", "w3.org", "developer.mozilla.org", "react.dev",
    "fastapi.tiangolo.com", "docs.pydantic.dev", "docs.docker.com",
    "kubernetes.io", "doc.rust-lang.org", "go.dev", "nodejs.org",
    "arxiv.org", "en.wikipedia.org",
}


def primary_documentation_domain(subject: str) -> str | None:
    """Return a domain only for subjects with an explicitly verified mapping."""
    return _PRIMARY_DOMAINS.get(subject.strip().casefold())


def primary_documentation_search_scope(subject: str) -> str | None:
    """Use the current documentation branch when the provider supports path scopes."""
    return _PRIMARY_SEARCH_SCOPES.get(subject.strip().casefold())


def is_primary_documentation_source(subject: str, url: str) -> bool:
    domain = primary_documentation_domain(subject)
    host = (urlsplit(url).hostname or "").casefold().rstrip(".")
    return bool(domain and (host == domain or host.endswith(f".{domain}")))


def source_authority_score(url: str, subject: str | None = None) -> int:
    """Return a discovery-order preference, never a verification verdict."""
    host = (urlsplit(url).hostname or "").casefold().rstrip(".")
    if not host:
        return 0
    if subject and is_primary_documentation_source(subject, url):
        return 30
    if any(host == item or host.endswith(f".{item}") for item in _AUTHORITATIVE_HOSTS):
        return 20
    if host.endswith(_HIGH_AUTHORITY_SUFFIXES):
        return 15
    if host.startswith("docs.") or "/docs/" in urlsplit(url).path:
        return 10
    return 0


def rank_search_results(
    query: str,
    results: Sequence[NormalizedResult],
    subject: str | None = None,
) -> list[NormalizedResult]:
    """Rank result titles/snippets by query relevance, with authority as a tie-breaker."""
    passages = [" ".join(part for part in (item.get("title", ""), item.get("snippet", "")) if part)
                for item in results]
    relevance = bm25_scores(query, passages)
    ranked = sorted(enumerate(results), key=lambda pair: (
        -relevance[pair[0]],
        -source_authority_score(pair[1].get("url", ""), subject),
        pair[0],
    ))
    return [item for _, item in ranked]
