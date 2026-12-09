from datetime import UTC, datetime

import pytest

from app.corpus import ResearchCorpus
from app.models.source import Source
from app.search.base import NormalizedResult


def _result(url: str, provider: str = "tavily", title: str = "Search title") -> NormalizedResult:
    return {"url": url, "provider": provider, "title": title, "snippet": "Provider snippet"}


def _page(url: str, text: str = "Text from the retrieved page.", **metadata) -> Source:
    return Source(url=url, title="Page title", extracted_text=text, **metadata)


def test_collapses_url_fragments_and_default_ports_but_preserves_discoveries():
    corpus = ResearchCorpus()
    first = _result("https://EXAMPLE.org:443/reference#overview")
    initial = corpus.add_search_result(first, query="overview")
    corpus.add_search_result(first, query="overview")
    second = corpus.add_search_result(
        _result("https://example.org/reference#details", "duckduckgo", "Related topic"),
        query="details",
    )
    corpus.add_search_result(first, query="another question")

    assert corpus.sources() == (initial,)
    assert initial == second == corpus.get("https://example.org/reference")
    observations = corpus.discoveries("https://example.org/reference")
    assert [(item.provider, item.query) for item in observations] == [
        ("tavily", "overview"), ("duckduckgo", "details"), ("tavily", "another question"),
    ]
    assert [item.url.fragment for item in observations] == ["overview", "details", "overview"]
    assert observations[1].title == "Related topic"
    assert observations[0].snippet == "Provider snippet"
    assert corpus.documents() == ()


def test_distinct_query_strings_and_paths_remain_separate():
    corpus = ResearchCorpus()
    urls = [
        "https://example.org/guide?version=1",
        "https://example.org/guide?version=2",
        "https://example.org/guide/?version=1",
        "https://example.org/guide?version=1&lang=en",
        "https://example.org/guide?lang=en&version=1",
    ]
    for url in urls:
        corpus.add_search_result(_result(url), query="guide")

    assert [str(source.url) for source in corpus.sources()] == urls
    assert len({source.source_id for source in corpus.sources()}) == len(urls)


def test_python_documentation_highlight_parameter_does_not_duplicate_a_source():
    corpus = ResearchCorpus()
    highlighted = _result("https://docs.python.org/3/library/asyncio-task.html?highlight=asyncio+sleep")
    first = corpus.add_search_result(highlighted, query="to_thread operation")
    second = corpus.add_search_result(
        _result("https://docs.python.org/3/library/asyncio-task.html"), query="context propagation",
    )

    assert first.source_id == second.source_id
    assert len(corpus.sources()) == 1
    assert [item.query for item in corpus.discoveries(second.url)] == [
        "to_thread operation", "context propagation",
    ]
    # Other query strings may select real content and are still significant.
    versioned = corpus.add_search_result(
        _result("https://docs.python.org/3/library/asyncio-task.html?version=3.12"), query="old docs",
    )
    assert versioned.source_id != first.source_id


def test_retrieval_upgrades_candidate_and_preserves_page_and_search_metadata():
    corpus = ResearchCorpus()
    url = "https://example.org/article"
    candidate = corpus.add_search_result(_result(url), query="article")
    retrieved_at = datetime(2026, 11, 27, tzinfo=UTC)
    page = corpus.add_source(
        _page(url, content_type="text/html", canonical_url=url, retrieved_at=retrieved_at)
    )
    repeated = corpus.add_search_result(_result(url, "duckduckgo"), query="article")

    assert page.source_id == candidate.source_id
    assert page == repeated == corpus.get(url)
    assert corpus.sources() == (page,)
    assert page.title == "Page title"
    assert page.content_type == "text/html"
    assert page.retrieved_at == retrieved_at
    assert page.extracted_text == "Text from the retrieved page."
    assert str(page.canonical_url) == url
    assert len(corpus.discoveries(url)) == 2
    assert corpus.documents()[0].sources[0].source_id == page.source_id


def test_recorded_redirect_resolves_to_retrieved_url_with_discovery_provenance():
    corpus = ResearchCorpus()
    requested = "https://example.org/old"
    final = "https://example.net/article"
    corpus.add_search_result(_result(requested), query="old address")
    corpus.add_search_result(_result(final), query="direct address")

    page = corpus.add_source(_page(final), requested_url=requested)

    assert corpus.sources() == (page,)
    assert corpus.get(requested + "#fragment") == corpus.get(final) == page
    assert str(corpus.documents()[0].sources[0].url) == final
    assert [str(item.url) for item in corpus.discoveries(final)] == [requested, final]
    assert corpus.discoveries(requested) == corpus.discoveries(final)

    direct = corpus.add_source(_page(requested, "The previous alias now has its own page."))
    assert corpus.get(requested) == direct
    assert [str(item.url) for item in corpus.discoveries(final)] == [final]
    assert len(corpus.sources()) == 2


def test_identical_text_yields_one_document_with_all_original_urls():
    corpus = ResearchCorpus()
    original = corpus.add_source(_page("https://example.org/a", "First paragraph.\nSecond paragraph."))
    mirror = corpus.add_source(_page("https://example.net/b", "\nFirst paragraph.\r\nSecond paragraph.\n"))
    distinct = corpus.add_source(_page("https://example.org/c", "First paragraph.\n  Second paragraph."))

    first, second = corpus.documents()
    assert first.text == original.extracted_text
    assert [(ref.url, ref.source_id) for ref in first.sources] == [
        (original.url, original.source_id), (mirror.url, mirror.source_id),
    ]
    assert second.text == distinct.extracted_text
    assert first.fingerprint != second.fingerprint
    assert len(corpus.sources()) == 3


def test_canonical_hint_does_not_merge_different_pages():
    corpus = ResearchCorpus()
    canonical = "https://example.org/article"
    corpus.add_source(_page(canonical, "Original document."))
    variant = corpus.add_source(
        _page("https://example.org/article?version=2", "Revised document.", canonical_url=canonical)
    )

    assert len(corpus.sources()) == len(corpus.documents()) == 2
    assert str(variant.canonical_url) == canonical


def test_same_url_refresh_replaces_content_without_changing_identity():
    corpus = ResearchCorpus()
    url = "https://example.org/article"
    before = corpus.add_source(_page(url, "Version 1"))
    fingerprint = corpus.documents()[0].fingerprint
    after = corpus.add_source(_page(url, "Version 2"))

    assert before.source_id == after.source_id
    assert corpus.sources() == (after,)
    assert len(corpus.documents()) == 1
    assert corpus.documents()[0].text == "Version 2"
    assert corpus.documents()[0].fingerprint != fingerprint


def test_corpus_instances_and_returned_source_models_are_independent():
    corpus = ResearchCorpus()
    other = ResearchCorpus()
    url = "https://example.org/article"
    page = _page(url)
    stored = corpus.add_source(page)
    page.extracted_text = "Modified caller input."
    stored.title = "Modified caller output."

    assert other.get(url) is None
    assert other.sources() == ()
    assert corpus.get(url).title == "Page title"
    assert corpus.documents()[0].text == "Text from the retrieved page."


@pytest.mark.parametrize("url", ["file:///tmp/file", "https://user:password@example.org/"])
def test_rejects_invalid_or_credential_bearing_urls_without_leaking_credentials(url):
    corpus = ResearchCorpus()
    with pytest.raises(ValueError) as error:
        corpus.add_search_result(_result(url), query="query")
    assert "password" not in str(error.value)
    assert corpus.sources() == ()


def test_empty_retrieval_and_invalid_redirect_leave_corpus_unchanged():
    corpus = ResearchCorpus()
    url = "https://example.org/"
    candidate = corpus.add_search_result(_result(url), query="query")
    with pytest.raises(ValueError, match="extracted text"):
        corpus.add_source(_page(url, " \n"))
    with pytest.raises(ValueError, match="credentials"):
        corpus.add_source(_page(url), requested_url="https://user:secret@example.net/")
    assert corpus.sources() == (candidate,)
    assert corpus.documents() == ()
