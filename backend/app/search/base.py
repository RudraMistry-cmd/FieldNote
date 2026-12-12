from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, NotRequired, TypedDict

from pydantic import BaseModel, Field, field_validator

if TYPE_CHECKING:
    from app.core.config import Settings


class SearchProviderError(RuntimeError):
    """A sanitized operational failure from a search provider."""


class NormalizedResult(TypedDict):
    """A normalized search result returned by any provider."""

    title: str
    url: str
    provider: str
    snippet: NotRequired[str | None]


class SearchRequest(BaseModel):
    """A request to a search provider."""

    query: str = Field(min_length=1, description="The search query string.")
    language: str | None = Field(default=None, min_length=2, max_length=16)
    timeout_seconds: float | None = Field(default=None, gt=0)

    limit: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of results to return.",
    )

    @field_validator("query")
    @classmethod
    def query_must_not_be_whitespace_only(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("query must not be whitespace-only")
        return value


class SearchProvider(ABC):
    """A provider-independent synchronous search interface."""

    @classmethod
    def from_settings(cls, settings: Settings) -> SearchProvider:
        return cls()

    @abstractmethod
    def search(self, request: SearchRequest) -> list[NormalizedResult]:
        """Run a search and return a list of normalized results."""
