from __future__ import annotations

import pytest

from app.search.base import SearchRequest, NormalizedResult


def test_search_request_requires_non_empty_query() -> None:
    with pytest.raises(ValueError, match="whitespace-only"):
        SearchRequest(query="   ")


def test_search_request_validates_limit() -> None:
    # limit below minimum should raise
    with pytest.raises(ValueError):
        SearchRequest(query="test", limit=0)

    # limit above maximum should raise
    with pytest.raises(ValueError):
        SearchRequest(query="test", limit=101)


def test_normalized_result_can_be_constructed() -> None:
    result: NormalizedResult = {
        "title": "Example",
        "url": "https://example.com",
        "snippet": "A description.",
        "provider": "test",
    }
    assert result["title"] == "Example"
    assert result["url"] == "https://example.com"
    assert result["snippet"] == "A description."
    assert result["provider"] == "test"


def test_normalized_result_minimal() -> None:
    """A result requires title, URL, and provider; snippet is optional."""
    result: NormalizedResult = {
        "title": "Mini",
        "url": "https://mini.com",
        "provider": "test",
    }
    assert result["title"] == "Mini"
    assert result["url"] == "https://mini.com"
    assert result["provider"] == "test"
    assert "snippet" not in result


def test_search_request_whitespace_rejected() -> None:
    with pytest.raises(ValueError):
        SearchRequest(query="\t\n")