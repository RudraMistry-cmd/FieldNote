"""Execute one research plan against the configured search and retrieval services."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import zip_longest

from pydantic import HttpUrl, ValidationError

from app.core.model_preferences import load_model_settings
from app.corpus import ResearchCorpus
from app.llm import ModelProvider, ModelProviderError, get_configured_model_provider
from app.models.research import ModelResponseDebug, ResearchRequest, ResearchResult, ResearchStatus
from app.models.source import Source
from app.planning import ResearchPlan, ResearchPlanningError, plan_research
from app.search.base import SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import get_configured_provider
from app.web import WebpageFetchError, WebpageFetcher

_SEARCH_LIMIT = 8
_RESULTS_PER_QUERY = 3
_FETCH_LIMIT = 8


@dataclass
class ResearchCollection:
    """The executed plan, its source provenance, and observed failures."""

    plan: ResearchPlan
    corpus: ResearchCorpus
    queries_attempted: tuple[str, ...]
    search_failures: int
    invalid_results: int
    retrieval_failures: int


def _queries(plan: ResearchPlan) -> tuple[str, ...]:
    unique: dict[str, str] = {}
    for depth in zip_longest(*(task.queries for task in plan.tasks)):
        for query in depth:
            if query is not None:
                unique.setdefault(" ".join(query.split()).casefold(), query)
    return tuple(unique.values())[:_SEARCH_LIMIT]


def collect_research(
    request: ResearchRequest,
    model: ModelProvider,
    search: SearchProvider,
    fetch: Callable[[str | HttpUrl], Source],
) -> ResearchCollection:
    """Plan, search, and collect page text without synthesizing an answer."""
    plan = plan_research(request, model)
    corpus = ResearchCorpus()
    queries = _queries(plan)
    batches: list[list[str]] = []
    search_failures = invalid_results = retrieval_failures = 0
    for query in queries:
        try:
            results = search.search(SearchRequest(query=query, limit=_RESULTS_PER_QUERY))
        except SearchProviderError:
            search_failures += 1
            continue
        batch: list[str] = []
        for result in results[:_RESULTS_PER_QUERY]:
            try:
                corpus.add_search_result(result, query=query)
                batch.append(result["url"])
            except ValueError:
                invalid_results += 1
        if batch:
            batches.append(batch)

    attempted: set[str] = set()
    for rank in zip_longest(*batches):
        for url in rank:
            if url is None or len(attempted) >= _FETCH_LIMIT:
                continue
            known = corpus.get(url)
            if known is None or known.source_id is None or known.extracted_text or known.source_id in attempted:
                continue
            attempted.add(known.source_id)
            try:
                corpus.add_source(fetch(url), requested_url=url)
            except (WebpageFetchError, ValueError):
                retrieval_failures += 1

    return ResearchCollection(plan, corpus, queries, search_failures, invalid_results, retrieval_failures)


def _debug_response(response) -> ModelResponseDebug:
    return ModelResponseDebug(
        provider=response.provider,
        model=response.model,
        finish_reason=response.finish_reason,
        text=response.text,
    )


def _failed(message: str, *, model_response: ModelResponseDebug | None = None) -> ResearchResult:
    return ResearchResult(
        status=ResearchStatus.FAILED,
        error=message,
        model_response=model_response,
        completed_at=datetime.now(UTC),
    )


class ConfiguredResearchRunner:
    """Collect source evidence using the current backend settings."""

    def run(self, request: ResearchRequest) -> ResearchResult:
        try:
            settings = load_model_settings()
            if settings.model_provider is None:
                return _failed("Choose a research model in Fieldnote Settings before starting a job.")
            model = get_configured_model_provider(settings)
        except (OSError, ValidationError):
            return _failed("Check the saved model settings and backend configuration.")
        except ModelProviderError as error:
            return _failed(str(error))
        try:
            search = get_configured_provider(settings)
        except KeyError:
            return _failed("Select a supported search provider in the backend settings.")

        try:
            collection = collect_research(request, model, search, WebpageFetcher().fetch)
        except ModelProviderError as error:
            return _failed(str(error))
        except ResearchPlanningError as error:
            return _failed(
                str(error),
                model_response=_debug_response(error.response) if error.response else None,
            )

        sources = [source for source in collection.corpus.sources() if source.extracted_text]
        details = []
        if collection.search_failures:
            details.append(f"Search requests failed: {collection.search_failures}.")
        if collection.invalid_results:
            details.append(f"Invalid search results skipped: {collection.invalid_results}.")
        if collection.retrieval_failures:
            details.append(f"Page retrievals failed: {collection.retrieval_failures}.")
        if not sources:
            return _failed(
                " ".join(["No accessible webpage text was collected.", *details]),
                model_response=_debug_response(collection.plan.model_response),
            )
        return ResearchResult(
            status=ResearchStatus.PARTIAL,
            sources=sources,
            model_response=_debug_response(collection.plan.model_response),
            error=" ".join(["Source text is available. Answer synthesis is not implemented yet.", *details]),
            completed_at=datetime.now(UTC),
        )
