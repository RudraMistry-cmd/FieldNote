"""Execute one research plan against the configured search and retrieval services."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import zip_longest

from pydantic import HttpUrl, ValidationError

from app.core.model_preferences import load_model_settings
from app.adaptive import generate_follow_up_queries
from app.corpus import ResearchCorpus
from app.evidence import evaluate_evidence
from app.synthesis import SynthesisError, synthesize_answer
from app.llm import ModelProvider, ModelProviderError, get_configured_model_provider
from app.models.research import (
    FetchDebug,
    ModelResponseDebug,
    ResearchDebug,
    ResearchRequest,
    ResearchResult,
    ResearchStatus,
    SearchDebug,
)
from app.models.evidence import EvidenceReport
from app.models.source import Source
from app.planning import ResearchPlan, ResearchPlanningError, plan_research
from app.search.base import SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import get_configured_provider
from app.web import WebpageFetchError, WebpageFetcher

_SEARCH_LIMIT = 8
_RESULTS_PER_QUERY = 3
_FETCH_LIMIT = 8
_FOLLOW_UP_SEARCH_LIMIT = 4


@dataclass
class ResearchCollection:
    """The executed plan, its source provenance, and observed failures."""

    plan: ResearchPlan
    corpus: ResearchCorpus
    queries_attempted: tuple[str, ...]
    search_failures: int
    invalid_results: int
    retrieval_failures: int
    search_debug: tuple[SearchDebug, ...]
    fetch_debug: tuple[FetchDebug, ...]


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
    search_debug: list[SearchDebug] = []
    all_queries = list(queries)

    def search_queries(query_batch: Iterable[str]) -> None:
        nonlocal search_failures, invalid_results
        for query in query_batch:
            try:
                results = search.search(SearchRequest(query=query, limit=_RESULTS_PER_QUERY))
            except SearchProviderError as error:
                search_failures += 1
                search_debug.append(SearchDebug(
                    query=query, status="failed", result_count=0, accepted_count=0,
                    invalid_count=0, error=str(error),
                ))
                continue
            batch: list[str] = []
            invalid_for_query = 0
            for result in results[:_RESULTS_PER_QUERY]:
                try:
                    corpus.add_search_result(result, query=query)
                    batch.append(result["url"])
                except ValueError:
                    invalid_results += 1
                    invalid_for_query += 1
            search_debug.append(SearchDebug(
                query=query,
                status="ok" if batch else "empty",
                result_count=len(results),
                accepted_count=len(batch),
                invalid_count=invalid_for_query,
                urls=batch,
            ))
            if batch:
                batches.append(batch)

    search_queries(all_queries)

    attempted: set[str] = set()
    fetch_debug: list[FetchDebug] = []
    def fetch_batches() -> None:
        nonlocal retrieval_failures
        for rank in zip_longest(*batches):
            for url in rank:
                if url is None or len(attempted) >= _FETCH_LIMIT:
                    continue
                known = corpus.get(url)
                if known is None or known.source_id is None or known.extracted_text or known.source_id in attempted:
                    continue
                attempted.add(known.source_id)
                try:
                    source = fetch(url)
                    corpus.add_source(source, requested_url=url)
                    fetch_debug.append(FetchDebug(
                        url=url, status="fetched",
                        extracted_characters=len(source.extracted_text or ""),
                    ))
                except WebpageFetchError as error:
                    retrieval_failures += 1
                    fetch_debug.append(FetchDebug(url=url, status="failed", error=str(error)))
                except ValueError:
                    retrieval_failures += 1
                    fetch_debug.append(FetchDebug(
                        url=url, status="failed", error="The fetcher returned an invalid source."
                    ))

    fetch_batches()

    gaps = tuple(item.query for item in search_debug if item.status != "ok")
    if retrieval_failures and not gaps:
        gaps = tuple(all_queries)
    follow_ups = generate_follow_up_queries(request, model, all_queries, gaps)
    if follow_ups:
        follow_ups = follow_ups[:_FOLLOW_UP_SEARCH_LIMIT]
        all_queries.extend(follow_ups)
        search_queries(follow_ups)
        fetch_batches()

    return ResearchCollection(
        plan, corpus, tuple(all_queries), search_failures, invalid_results, retrieval_failures,
        tuple(search_debug), tuple(fetch_debug),
    )


def _debug_response(response) -> ModelResponseDebug:
    return ModelResponseDebug(
        provider=response.provider,
        model=response.model,
        finish_reason=response.finish_reason,
        text=response.text,
    )


def _failed(
    message: str,
    *,
    model_response: ModelResponseDebug | None = None,
    research_debug: ResearchDebug | None = None,
    evidence: EvidenceReport | None = None,
) -> ResearchResult:
    return ResearchResult(
        status=ResearchStatus.FAILED,
        error=message,
        model_response=model_response,
        research_debug=research_debug,
        evidence=evidence,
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
        evidence = evaluate_evidence(request, sources, model)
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
                research_debug=ResearchDebug(
                    searches=list(collection.search_debug), fetches=list(collection.fetch_debug),
                ),
                evidence=evidence,
            )
        answer = None
        synthesis_error = None
        try:
            answer = synthesize_answer(request, sources, evidence, model)
        except SynthesisError as error:
            synthesis_error = str(error)
        if synthesis_error:
            details.append(f"Answer synthesis failed: {synthesis_error}")
        result_status = ResearchStatus.COMPLETED if answer and not details else ResearchStatus.PARTIAL
        result_error = " ".join(details) if details else None
        if answer is None and result_error is None:
            result_error = "Answer synthesis did not produce a usable answer."
        return ResearchResult(
            status=result_status,
            answer=answer,
            sources=sources,
            model_response=_debug_response(collection.plan.model_response),
            research_debug=ResearchDebug(
                searches=list(collection.search_debug), fetches=list(collection.fetch_debug),
            ),
            evidence=evidence,
            error=result_error,
            completed_at=datetime.now(UTC),
        )
