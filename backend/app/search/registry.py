from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from app.search.base import SearchProvider

if TYPE_CHECKING:
    from app.core.config import Settings


_provider_registry: dict[str, type[SearchProvider]] = {}


def _load_builtin_providers() -> None:
    from app.search.providers import first_provider as _first_provider  # noqa: F401
    from app.search.providers import fallback as _fallback  # noqa: F401
    from app.search.providers import searxng as _searxng  # noqa: F401
    from app.search.providers import tavily as _tavily  # noqa: F401


def register(
    provider_name: str,
) -> Callable[[type[SearchProvider]], type[SearchProvider]]:
    """Register a provider class under the given name."""

    def decorator(cls: type[SearchProvider]) -> type[SearchProvider]:
        _provider_registry[provider_name.lower()] = cls
        return cls

    return decorator


def get_provider(provider_name: str) -> type[SearchProvider]:
    """Return the registered provider class, or raise KeyError."""

    _load_builtin_providers()
    key = provider_name.lower()
    if key not in _provider_registry:
        raise KeyError(f"Unknown search provider: {provider_name!r}")
    return _provider_registry[key]


def available_providers() -> list[str]:
    """Return the names of all registered search providers."""

    _load_builtin_providers()
    return sorted(_provider_registry)


def get_configured_provider(settings: Settings | None = None) -> SearchProvider:
    """Build the provider selected by settings, defaulting to DuckDuckGo."""

    if settings is None:
        from app.core.config import Settings

        settings = Settings()

    provider_name = (settings.search_provider or "duckduckgo").lower()
    return get_provider(provider_name).from_settings(settings)


__all__ = [
    "available_providers",
    "get_configured_provider",
    "get_provider",
    "register",
    "SearchProvider",
]
