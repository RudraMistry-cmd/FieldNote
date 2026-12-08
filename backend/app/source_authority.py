"""Small, explicit registry of first-party documentation domains."""

from urllib.parse import urlsplit


_PRIMARY_DOMAINS = {
    "sqlite": "sqlite.org",
    "postgresql": "postgresql.org",
}
_PRIMARY_SEARCH_SCOPES = {
    "sqlite": "sqlite.org",
    "postgresql": "postgresql.org/docs/current",
    "asyncio.create_task": "docs.python.org/3/library/asyncio-task.html",
    "asyncio.to_thread": "docs.python.org/3/library/asyncio-task.html",
    "contextvars.context": "docs.python.org/3/library/contextvars.html",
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
