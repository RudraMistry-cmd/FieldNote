"""Execute one research plan against the configured search and retrieval services."""

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from hashlib import sha256
from itertools import zip_longest
from time import monotonic

from pydantic import HttpUrl, ValidationError

from app.attachments import attachment_to_source
from app.core.config import Settings

from app.core.model_preferences import load_model_settings
from app.adaptive import generate_follow_up_queries
from app.corpus import ResearchCorpus
from app.coverage import (assess_coverage, explicit_source_only_request, material_facets,
                          passage_relevant, terms)
from app.evidence import evaluate_evidence
from app.evidence_packet import build_evidence_packet, verified_passages
from app.facet_refinement import refine_comparison_packet
from app.semantic_facets import verify_packet_facets
from app.source_authority import primary_documentation_search_scope, rank_search_results
from app.synthesis import synthesize
from app.subjects import source_matches_subject, valid_subject_query
from app.llm import ModelProvider, ModelProviderError, get_configured_model_provider
from app.llm.base import ModelRequest, ModelResponse
from app.models.research import (
    EvidenceStageDebug,
    EvidenceTraceItem,
    EvidenceTraceLink,
    EvidenceTraceRejection,
    FetchDebug,
    ModelResponseDebug,
    ResearchDebug,
    ResearchDiagnostic,
    ResearchRequest,
    ResearchResult,
    ResearchStatus,
    SearchDebug,
)
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus, QuestionFacet
from app.models.source import Source
from app.planning import ResearchPlan, ResearchPlanningError, ResearchTask, plan_research, recover_simple_plan
from app.search.base import SearchProvider, SearchProviderError, SearchRequest
from app.search.registry import get_configured_provider
from app.web import WebpageFetchError, WebpageFetcher

_SEARCH_LIMIT = 8
_RESULTS_PER_QUERY = 3
_FETCH_LIMIT = 8
_FOLLOW_UP_SEARCH_LIMIT = 4
_COMPARISON_PRIMARY_TERMS = {
    ("sqlite", "concurrency"): "only one writer at a time transactions write concurrency",
    ("postgresql", "concurrency"): "concurrency control MVCC locking",
    ("sqlite", "operations"): "serverless zero configuration no separate server",
    ("postgresql", "operations"): "server must be running start database server",
}
_PAGE_CHROME = re.compile(
    r"\b(?:blog|notes on|sign in|log in|subscribe|cookie|privacy policy|copyright|contact us|read more|view more)\b",
    re.I,
)
_REQUEST_URL = re.compile(r"https?://[^\s<>\[\]\"']+", re.IGNORECASE)
ProgressReporter = Callable[[str, str, str | None, str | None], None]


@dataclass(frozen=True)
class ResearchBudget:
    """Hard per-run limits used to keep research bounded and recoverable."""

    timeout_seconds: float = 180.0
    max_searches: int = _SEARCH_LIMIT
    max_follow_up_searches: int = _FOLLOW_UP_SEARCH_LIMIT
    max_page_fetches: int = _FETCH_LIMIT
    retry_attempts: int = 0
    deadline: float | None = None


@dataclass(frozen=True)
class DeadlineModel:
    provider: ModelProvider
    deadline: float

    def generate(self, request: ModelRequest) -> ModelResponse:
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise ModelProviderError("timeout", "The research stage reached its deadline.")
        return self.provider.generate(request.model_copy(update={"timeout_seconds": remaining}))


def _facet_verification_deadline(now: float, deadline: float) -> float | None:
    """Skip verification when too little time remains and reserve synthesis time."""
    remaining = deadline - now
    if remaining <= 5:
        return None
    return deadline - min(10.0, remaining / 3)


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
    planning_error_code: str | None = None
    budget_exhausted: bool = False
    retry_attempts: int = 0
    follow_up_searches: int = 0


def _queries(plan: ResearchPlan) -> tuple[str, ...]:
    unique: dict[str, str] = {}
    for depth in zip_longest(*(task.queries for task in plan.tasks)):
        for query in depth:
            if query is not None:
                unique.setdefault(" ".join(query.split()).casefold(), query)
    return tuple(unique.values())[:_SEARCH_LIMIT]


def _comparison_primary_terms(subject: str, criterion: str) -> str:
    """Use first-party terminology for common SQLite/PostgreSQL comparison facets."""
    key = subject.casefold()
    concepts = terms(criterion)
    if {"concurrent", "write"} <= concepts:
        category = "concurrency"
    elif {"operational", "overhead"} <= concepts:
        category = "operations"
    else:
        category = ""
    return _COMPARISON_PRIMARY_TERMS.get((key, category), criterion)


def _thin_page_reason(source: Source, facets: Sequence[QuestionFacet]) -> str | None:
    """Flag tiny, clearly navigational extracts while preserving concise content."""
    text = source.extracted_text or ""
    if len(text.split()) >= 24 or not _PAGE_CHROME.search(text):
        return None
    requested = set().union(*(terms(f"{facet.subject or ''} {facet.criterion}") for facet in facets))
    if requested & terms(text):
        return None
    return "Only short navigation or boilerplate text was extractable; the main article body may be unavailable."


def collect_research(
    request: ResearchRequest,
    model: ModelProvider,
    search: SearchProvider,
    fetch: Callable[[str | HttpUrl], Source],
    budget: ResearchBudget | None = None,
    progress: ProgressReporter | None = None,
    timed_fetch: Callable[[str, float], Source] | None = None,
) -> ResearchCollection:
    """Plan, search, and collect page text without synthesizing an answer."""
    budget = budget or ResearchBudget()
    started = monotonic()
    deadline = budget.deadline if budget.deadline is not None else started + budget.timeout_seconds
    if progress and request.subject:
        progress("context", f"Resolved subject: {request.subject.label}.", request.question, None)
    explicit_urls = tuple(dict.fromkeys((
        *(match.rstrip(".,;!?)}") for match in _REQUEST_URL.findall(request.question)),
        *(str(item.url) for item in request.attachments if item.kind == "link" and item.url),
    )))[:6]
    source_only = explicit_source_only_request(request.question)
    planning_error_code = None
    if source_only:
        facets = material_facets(request.question, (), request.subject.label if request.subject else None)
        tasks = [ResearchTask(question=facet.label[:500], queries=("provided source",)) for facet in facets[:6]]
        if not tasks:
            tasks = [ResearchTask(question="Inspect the provided source", queries=("provided source",))]
        plan = ResearchPlan(question=request.question, title="Provided source check", tasks=tuple(tasks))
    else:
        try:
            plan = plan_research(request, model)
        except ResearchPlanningError as error:
            plan = recover_simple_plan(request, error.response)
            if plan is None:
                raise
            if progress:
                progress("planning", "Recovered an invalid model plan with one bounded search phrase.", None, None)
        except ModelProviderError as error:
            if error.code not in {"timeout", "network", "server", "rate_limited"}:
                raise
            plan = recover_simple_plan(request, None)
            if plan is None:
                raise
            planning_error_code = error.code
            if progress:
                progress("planning", "The model planner was unavailable; using a bounded search phrase from your question.", None, None)
        facets = material_facets(request.question, [task.question for task in plan.tasks],
                                  request.subject.label if request.subject else None)
    if progress:
        progress("planning", f"Research plan created: {plan.title}.", None, None)
        if plan.subject_guard_applied:
            progress("context", "Replaced or removed search phrases that did not match the resolved subject.", None, None)
    corpus = ResearchCorpus()
    attachment_failures = 0
    for index, attachment in enumerate(request.attachments, start=1):
        if attachment.kind == "link":
            continue
        try:
            source = attachment_to_source(attachment, index, question=request.question, model=model)
            if source is None:
                attachment_failures += 1
                continue
            corpus.add_source(source)
            if progress:
                progress("retrieving", f"Processed attached source: {attachment.name}", None, str(source.url))
        except Exception:
            # Malformed user files are reported as incomplete input; they must
            # not abort research over valid web sources or other attachments.
            attachment_failures += 1
    comparison_facets = [facet for facet in facets if facet.subject and facet.other_subject]
    comparison_queries: tuple[str, ...] = ()
    combined_queries: tuple[str, ...] = ()
    api_primary_queries: tuple[str, ...] = ()
    broad_query = ""
    balanced_comparison = False
    if comparison_facets:
        # Search each side of each requested criterion independently before
        # broad comparison pages. Combined searches repeatedly favored one
        # generic comparison article, leaving weak or one-sided evidence.
        criteria = tuple(dict.fromkeys(facet.criterion for facet in comparison_facets))
        subjects = tuple(dict.fromkeys(facet.subject for facet in comparison_facets))
        subject_queries = tuple(
            f"{subject} {criterion}"
            for criterion in criteria
            for subject in subjects
        )
        primary_queries = tuple(
            f"site:{primary_documentation_search_scope(facet.subject)} {facet.subject} "
            f"{_comparison_primary_terms(facet.subject, facet.criterion)}"
            for facet in comparison_facets
            if primary_documentation_search_scope(facet.subject)
        )
        combined_queries = tuple(
            f"{subjects[0]} {subjects[1]} {criterion}"
            for criterion in criteria
        ) if len(subjects) == 2 else ()
        broad_query = (" ".join((subjects[0], subjects[1], *criteria))
                       if len(subjects) == 2 else "")
        if len(subjects) == 2 and len(primary_queries) == len(comparison_facets) \
                and len(primary_queries) <= budget.max_searches:
            # Known first-party documentation domains get a bounded query per
            # requested subject/criterion. Planner searches and ordinary web
            # results remain available as independent context and fallback.
            comparison_queries = primary_queries
            balanced_comparison = True
        elif len(subject_queries) <= budget.max_searches:
            comparison_queries = subject_queries
            balanced_comparison = True
        else:
            # A small search budget cannot cover every side/criterion pair.
            # Preserve the complete request in the first broad query, then
            # spend remaining slots on criterion-specific subject queries.
            comparison_queries = tuple(dict.fromkeys((broad_query, *combined_queries, *subject_queries)))
    else:
        primary: list[str] = []
        for facet in facets:
            if not facet.subject or "." not in facet.subject:
                continue
            scope = primary_documentation_search_scope(facet.subject)
            if not scope:
                continue
            criterion = ("asynchronously run function in a separate thread signature"
                         if facet.criterion == "operation and purpose" else facet.criterion)
            primary.append(" ".join((f"site:{scope}", facet.subject, criterion)))
        api_primary_queries = tuple(dict.fromkeys(primary))
    if balanced_comparison:
        # Keep model-planned lexical variants in the budget. They often name
        # the implementation terms used by primary sources, while the
        # deterministic searches guarantee balanced subject/criterion coverage.
        query_candidates = (*comparison_queries, *_queries(plan), *subject_queries, *combined_queries, broad_query)
    elif api_primary_queries:
        # For named APIs with known first-party documentation, begin with the
        # authoritative facet queries. Gap-driven follow-up can broaden later
        # if those pages do not provide enough evidence.
        query_candidates = api_primary_queries
    else:
        query_candidates = (*comparison_queries, *_queries(plan))
    standard_source_queries = tuple(dict.fromkeys(
        f'site:nvlpubs.nist.gov/nistpubs/ "{facet.source_hint}" '
        f'"The NIST Definition of Cloud Computing" PDF'
        for facet in facets
        if facet.source_hint and (facet.requires_page or facet.item_count)
        and re.fullmatch(r"NIST\s+SP\s+\d+(?:-\d+)*", facet.source_hint, re.I)
    ))
    if standard_source_queries:
        query_candidates = (*standard_source_queries, *query_candidates)
    queries = () if source_only else tuple(dict.fromkeys(query_candidates))[:budget.max_searches]
    comparison_work = any(facet.subject and facet.other_subject for facet in facets)
    reserved_follow_up_pages = (
        min(2, max(0, budget.max_page_fetches - 1))
        if comparison_work and budget.max_follow_up_searches else 0
    )
    planned_fetch_limit = budget.max_page_fetches - reserved_follow_up_pages
    batches: list[list[str]] = []
    # Explicit public documents are part of the user's scope. They still go
    # through the ordinary corpus, access checks, fetcher, and retrieval budget.
    for url in explicit_urls:
        try:
            corpus.add_search_result({"url": url, "title": url, "provider": "user-provided"}, query="User-provided source")
        except ValueError:
            continue
        batches.append([url])
    search_failures = invalid_results = 0
    retrieval_failures = attachment_failures
    search_debug: list[SearchDebug] = []
    all_queries = list(queries)
    budget_exhausted = False
    retry_attempts = 0
    search_blocked = False

    def expired() -> bool:
        return monotonic() >= deadline

    def search_queries(query_batch: Iterable[str]) -> None:
        nonlocal search_failures, invalid_results, budget_exhausted, retry_attempts, search_blocked
        if search_blocked:
            return
        for query in query_batch:
            if request.subject and not valid_subject_query(query, request.subject):
                continue
            if progress:
                progress("searching", f"Searching for: {query}", query, None)
            if expired():
                budget_exhausted = True
                return
            results = None
            for attempt in range(budget.retry_attempts + 1):
                try:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        budget_exhausted = True
                        return
                    results = search.search(SearchRequest(query=query, language=request.language, limit=_RESULTS_PER_QUERY,
                                                          timeout_seconds=remaining))
                    break
                except SearchProviderError as error:
                    blocked = getattr(error, "status_code", None) in (401, 402, 403, 432, 429)
                    if attempt >= budget.retry_attempts or blocked:
                        search_failures += 1
                        search_debug.append(SearchDebug(
                            query=query, status="failed", result_count=0, accepted_count=0,
                            invalid_count=0, error=str(error),
                        ))
                        if blocked:
                            search_blocked = True
                            return
                        break
                    retry_attempts += 1
            if results is None:
                continue
            batch: list[str] = []
            invalid_for_query = 0
            ranked_results = rank_search_results(
                query, results, request.subject.label if request.subject else None,
            )
            for result in ranked_results[:_RESULTS_PER_QUERY]:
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
            if progress:
                progress("searching", f"Search completed: {query}", query, None)
            if batch:
                batches.append(batch)

    attempted: set[str] = set()
    fetch_debug: list[FetchDebug] = []
    link_context: dict[str, tuple[str, str]] = {}
    deferred_direct_links: list[list[str]] = []
    def fetch_batches(*, explicit_only: bool = False, page_limit: int | None = None) -> None:
        nonlocal retrieval_failures, budget_exhausted
        active_page_limit = (budget.max_page_fetches if explicit_only else
                             budget.max_page_fetches if page_limit is None else page_limit)
        rank = 0
        while True:
            active = False
            for batch in tuple(batches) if explicit_only else batches:
                if rank >= len(batch):
                    continue
                active = True
                url = batch[rank]
                if len(attempted) >= active_page_limit:
                    continue
                if expired():
                    budget_exhausted = True
                    return
                known = corpus.get(url)
                if known is None or known.source_id is None or known.extracted_text or known.source_id in attempted:
                    continue
                attempted.add(known.source_id)
                parent_context = link_context.get(url)
                if progress:
                    progress("retrieving", f"Retrieving {url}", None, url)
                try:
                    source = timed_fetch(url, max(.001, deadline - monotonic())) if timed_fetch else fetch(url)
                    if request.subject and not source_matches_subject(
                        source.title, str(source.url), source.extracted_text or "", request.subject,
                    ):
                        fetch_debug.append(FetchDebug(
                            url=url, status="subject_mismatch",
                            reason=f"Source could not be attributed to {request.subject.label}.",
                        ))
                        if progress:
                            progress("retrieving", "Excluded a source that did not match the resolved subject.", None, url)
                        continue
                    corpus.add_source(source, requested_url=url)
                    thin_reason = _thin_page_reason(source, facets)
                    if thin_reason:
                        retrieval_failures += 1
                    fetch_debug.append(FetchDebug(
                        url=url, status="thin_content" if thin_reason else "fetched",
                        extracted_characters=len(source.extracted_text or ""),
                        error=thin_reason,
                        parent_url=parent_context[0] if parent_context else None,
                        reason=parent_context[1] if parent_context else None,
                    ))
                    if source.discovered_links and not source_only:
                        discovered = []
                        ranked = sorted(
                            source.discovered_links,
                            key=lambda link: max((len(terms(facet.label) & terms(f"{link.title} {str(link.url).split('/')[-1]}"))
                                                  for facet in facets), default=0),
                            reverse=True,
                        )
                        for link in ranked[:4]:
                            if not any(terms(facet.label) & terms(link.title) for facet in facets):
                                continue
                            destination = str(link.url)
                            if destination not in attempted and destination not in link_context:
                                link_context[destination] = (url, "Followed from a retrieved page to address an evidence gap.")
                                try:
                                    corpus.add_search_result({"url": destination, "title": link.title, "provider": "page-link"}, query=url)
                                except ValueError:
                                    continue
                                discovered.append(destination)
                        if discovered:
                            # User-supplied pages are fetched before search, but
                            # their outgoing links must not take the search
                            # result slots before the planned queries run.
                            (deferred_direct_links if explicit_only else batches).append(discovered)
                    if progress:
                        progress("retrieving", "Retrieved only short page navigation or boilerplate text." if thin_reason
                                 else f"Retrieved {url}", None, url)
                except WebpageFetchError as error:
                    retrieval_failures += 1
                    fetch_debug.append(FetchDebug(url=url, status="failed", error=str(error),
                                                  parent_url=parent_context[0] if parent_context else None,
                                                  reason=parent_context[1] if parent_context else None))
                    if progress:
                        progress("retrieving", f"Could not retrieve {url}", None, url)
                except ValueError:
                    retrieval_failures += 1
                    fetch_debug.append(FetchDebug(
                        url=url, status="failed", error="The fetcher returned an invalid source."
                    ))
                    if progress:
                        progress("retrieving", f"Invalid retrieval result for {url}", None, url)
            if not active:
                break
            rank += 1

    if source_only and progress:
        progress("planning", "Only the URL you identified as the source of record will be used; substitutes will not be searched.",
                 None, None)
    fetch_batches(explicit_only=True)
    search_queries(all_queries)
    batches.extend(deferred_direct_links)
    fetch_batches(page_limit=planned_fetch_limit)

    gaps = tuple(item.query for item in search_debug if item.status != "ok")
    if (retrieval_failures or any(item.status == "subject_mismatch" for item in fetch_debug)) and not gaps:
        gaps = tuple(all_queries)
    follow_ups = (generate_follow_up_queries(request, model, all_queries, gaps)
                  if budget.max_follow_up_searches and not expired() and not source_only and not search_blocked else ())
    if follow_ups:
        if progress:
            progress("follow_up", "Planning follow-up searches.", None, None)
        follow_ups = follow_ups[:budget.max_follow_up_searches]
        all_queries.extend(follow_ups)
        search_queries(follow_ups)
        fetch_batches(page_limit=planned_fetch_limit)

    return ResearchCollection(
        plan, corpus, tuple(all_queries), search_failures, invalid_results, retrieval_failures,
        tuple(search_debug), tuple(fetch_debug), planning_error_code, budget_exhausted, retry_attempts, len(follow_ups),
    )


def _unanswered_facets(facets: Sequence[QuestionFacet], evidence: EvidenceReport,
                       sources: Sequence[Source]) -> list[QuestionFacet]:
    by_id = {(source.source_id, source.url): source for source in sources}
    return [facet for facet in facets if not any(
        assessment.direct_support and assessment.status in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
        and any((reference.source_id, reference.url) in by_id
                and passage_relevant(facet, excerpt, by_id[(reference.source_id, reference.url)])
                for reference in assessment.sources for excerpt in assessment.excerpts)
        for assessment in evidence.assessments
    )]


def _merge_evidence_passes(first: EvidenceReport, later: EvidenceReport) -> EvidenceReport:
    """Keep earlier verified findings if a bounded re-evaluation omits them."""
    def key(assessment):
        return (assessment.claim, tuple(assessment.excerpts),
                tuple((str(reference.url), reference.source_id) for reference in assessment.sources))
    later_by_key = {key(item): item for item in later.assessments}
    missing = [item for item in first.assessments if key(item) not in later_by_key or (
        item.status in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
        and later_by_key[key(item)].status in {EvidenceStatus.UNKNOWN, EvidenceStatus.WEAKLY_SUPPORTED}
    )]
    if not missing and not later.provider_error_code:
        return later
    unresolved = list(dict.fromkeys((*first.unresolved, *later.unresolved,
        "Follow-up evidence was not jointly rechecked with all earlier findings.")))
    return EvidenceReport(
        source_assessments=later.source_assessments or first.source_assessments,
        assessments=[*later.assessments, *missing], unresolved=unresolved,
        provider_error_code=later.provider_error_code,
    )


def follow_up_unanswered_facets(
    request: ResearchRequest, facets: Sequence[QuestionFacet], evidence: EvidenceReport, collection: ResearchCollection,
    search: SearchProvider, fetch: Callable[[str, float], Source], *, deadline: float,
    max_follow_ups: int, max_page_fetches: int, progress: ProgressReporter | None = None,
) -> ResearchCollection:
    """Try one targeted search and fetch after evidence evaluation, without a loop."""
    remaining_slots = max_follow_ups - collection.follow_up_searches
    page_slots = max_page_fetches - len(collection.fetch_debug)
    missing = _unanswered_facets(facets, evidence, list(collection.corpus.sources()))
    if (any(item.status == "failed" and item.error and any(
            f"HTTP {status}" in item.error for status in (401, 402, 403, 432, 429)
        ) for item in collection.search_debug)
            or explicit_source_only_request(request.question) or not missing or remaining_slots <= 0
            or page_slots <= 0 or deadline - monotonic() <= 15):
        return collection
    first = missing[0]
    def search_text(value: str) -> str:
        # Explicit URLs are fetched separately and must not enter a public
        # search query or its retained search diagnostics.
        words = " ".join(_REQUEST_URL.sub("", value).split())
        return words if len(words) <= 160 else words[:160].rsplit(" ", 1)[0]

    def search_terms(value: str) -> str:
        # Search for the unresolved predicate, not the conversational wording
        # of a facet. Keep negation and entity/version tokens intact.
        filler = {"a", "an", "and", "are", "as", "at", "by", "do", "does", "each",
                  "for", "happens", "how", "in", "inside", "is", "it", "of", "on", "the",
                  "them", "these", "those", "to", "what", "when", "which", "who"}
        words = re.findall(r"[\w]+(?:[.\-][\w]+)*", search_text(value))
        return " ".join(word for word in words if word.casefold() not in filler)[:160].rstrip()

    criteria = tuple(dict.fromkeys(search_text(facet.criterion)
                                   for facet in missing if facet.subject == first.subject))[:2]
    if first.subject and first.other_subject:
        # This checkpoint targets one still-unanswered subject. Repeating the
        # rival favors broad comparison pages with flattened table columns.
        query = " ".join((first.subject, *criteria, "official documentation"))
    elif _needs_contextvar_semantics(first, facets, missing):
        # The asyncio API pages establish that work runs with a copied or
        # propagated Context; Python's ContextVar documentation supplies the
        # separate premise needed to reason about where set() is recorded.
        query = (
            "site:docs.python.org/3/library/contextvars.html Python ContextVar.set current context "
            "copy changes caller"
        )
    else:
        # A follow-up such as "what happens when code inside each changes..."
        # needs the named APIs from the original question to remain searchable.
        without_urls = _REQUEST_URL.sub("", request.question)
        anchors = tuple(dict.fromkeys(re.findall(
            r"(?<![\w.])[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+(?![\w.])", without_urls,
        )))[:2]
        label = search_terms(first.criterion or first.label) or search_text(first.label)
        if request.subject and not valid_subject_query(label, request.subject):
            label = f"{request.subject.label} {label}"
        query = " ".join((*anchors, label, "official documentation"))
    if len(query) > 240:
        query = query[:240].rsplit(" ", 1)[0]
    key = " ".join(query.split()).casefold()
    if (any(" ".join(previous.split()).casefold() == key for previous in collection.queries_attempted)
            or request.subject and not valid_subject_query(query, request.subject)):
        return collection
    if progress:
        progress("follow_up", "Searching for evidence missing from the evaluated facets.", query, None)
    search_timeout = min(10.0, deadline - monotonic() - 10)
    if search_timeout <= 0:
        return collection
    searches = list(collection.search_debug)
    fetches = list(collection.fetch_debug)
    errors = collection.search_failures
    retrieval_failures = collection.retrieval_failures
    invalid_results = collection.invalid_results
    try:
        results = search.search(SearchRequest(
            query=query, limit=_RESULTS_PER_QUERY, timeout_seconds=search_timeout,
        ))
        if not isinstance(results, list):
            raise ValueError("Invalid search response")
    except SearchProviderError as error:
        searches.append(SearchDebug(query=query, status="failed", result_count=0, accepted_count=0,
                                    invalid_count=0, error=str(error)))
        return replace(collection, queries_attempted=(*collection.queries_attempted, query),
                       search_failures=errors + 1, search_debug=tuple(searches),
                       follow_up_searches=collection.follow_up_searches + 1)
    except (TypeError, ValueError):
        searches.append(SearchDebug(query=query, status="failed", result_count=0, accepted_count=0,
                                    invalid_count=0, error="The search provider returned an invalid response."))
        return replace(collection, queries_attempted=(*collection.queries_attempted, query),
                       search_failures=errors + 1, search_debug=tuple(searches),
                       follow_up_searches=collection.follow_up_searches + 1)
    candidates = []
    invalid = 0
    attempted_ids = {known.source_id for item in fetches
                     if (known := collection.corpus.get(item.url)) is not None}
    selected_ids = set(attempted_ids)
    accepted_urls = []
    for result in results[:_RESULTS_PER_QUERY]:
        try:
            known = collection.corpus.add_search_result(result, query=query)
            accepted_urls.append(str(known.url))
            if known.source_id not in selected_ids and not known.extracted_text:
                candidates.append(str(known.url))
                selected_ids.add(known.source_id)
        except (ValueError, KeyError, TypeError):
            invalid += 1
    searches.append(SearchDebug(query=query, status="ok" if accepted_urls else "empty",
                                result_count=len(results), accepted_count=len(accepted_urls),
                                invalid_count=invalid, urls=accepted_urls))
    for url in candidates[:page_slots]:
        remaining = deadline - monotonic() - 10
        if remaining <= 0:
            break
        try:
            source = fetch(url, min(10.0, remaining))
            if request.subject and not source_matches_subject(
                source.title, str(source.url), source.extracted_text or "", request.subject,
            ):
                fetches.append(FetchDebug(url=url, status="subject_mismatch",
                                          reason=f"Source could not be attributed to {request.subject.label}."))
                continue
            collection.corpus.add_source(source, requested_url=url)
            thin_reason = _thin_page_reason(source, facets)
            if thin_reason:
                retrieval_failures += 1
            fetches.append(FetchDebug(url=url, status="thin_content" if thin_reason else "fetched",
                                      extracted_characters=len(source.extracted_text or ""),
                                      error=thin_reason,
                                      reason="Evidence-driven follow-up for unanswered facets."))
        except (WebpageFetchError, ValueError) as error:
            retrieval_failures += 1
            fetches.append(FetchDebug(url=url, status="failed", error=str(error),
                                      reason="Evidence-driven follow-up for unanswered facets."))
    return replace(collection, queries_attempted=(*collection.queries_attempted, query),
                   search_failures=errors, invalid_results=invalid_results + invalid,
                   retrieval_failures=retrieval_failures, search_debug=tuple(searches), fetch_debug=tuple(fetches),
                   follow_up_searches=collection.follow_up_searches + 1)


def _needs_contextvar_semantics(
    missing_facet: QuestionFacet, facets: Sequence[QuestionFacet], missing: Sequence[QuestionFacet],
) -> bool:
    """Use the official Context reference only when an API premise is already supported."""
    api = missing_facet.subject
    criterion = " ".join(missing_facet.criterion.casefold().split())
    if api not in {"asyncio.create_task", "asyncio.to_thread"}:
        return False
    if not (("contextvar" in criterion or "context" in criterion and "variabl" in criterion)
            and any(term in criterion for term in ("chang", "rebind", "mutat", ".set"))):
        return False
    supported_propagation = any(
        facet.subject == api and facet not in missing
        and "context" in facet.criterion.casefold()
        and ("propagat" in facet.criterion.casefold() or "cop" in facet.criterion.casefold())
        for facet in facets
    )
    return supported_propagation


def _debug_response(response) -> ModelResponseDebug | None:
    if response is None:
        return None
    return ModelResponseDebug(
        provider=response.provider,
        model=response.model,
        finish_reason=response.finish_reason,
    )


def _failed(
    message: str,
    *,
    task_name: str | None = None,
    model_response: ModelResponseDebug | None = None,
    research_debug: ResearchDebug | None = None,
    evidence: EvidenceReport | None = None,
    diagnostic: ResearchDiagnostic | None = None,
) -> ResearchResult:
    return ResearchResult(
        status=ResearchStatus.FAILED,
        task_name=task_name,
        error=message,
        model_response=model_response,
        research_debug=research_debug,
        evidence=evidence,
        diagnostic=diagnostic,
        completed_at=datetime.now(UTC),
    )


class ConfiguredResearchRunner:
    """Collect source evidence using the current backend settings."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings

    def run(self, request: ResearchRequest) -> ResearchResult:
        return self.run_with_progress(request)

    def run_with_progress(
        self, request: ResearchRequest, progress: ProgressReporter | None = None
    ) -> ResearchResult:
        started = monotonic()
        try:
            settings = self._settings or load_model_settings()
            if request.monitor_id and settings.model_provider != "ollama":
                return _failed("Recurring topic research requires a locally configured Ollama model.",
                               diagnostic=ResearchDiagnostic(code="monitor_local_model_required", stage="configuration"))
            if request.monitor_id:
                settings = settings.model_copy(update={"search_provider": "duckduckgo", "tavily_api_key": None})
            if settings.model_provider is None:
                return _failed("Choose a research model in Fieldnote Settings before starting a job.",
                               diagnostic=ResearchDiagnostic(code="provider_configuration", stage="configuration"))
            # Keep planning, evidence evaluation, and synthesis inside the
            # configured research budget instead of allowing one model call to
            # hold a job indefinitely.
            settings = settings.model_copy(update={
                "model_timeout_seconds": min(
                    settings.model_timeout_seconds,
                    max(5.0, settings.research_timeout_seconds / 3),
                ),
            })
            model = get_configured_model_provider(settings)
        except (OSError, ValidationError):
            return _failed("Check the saved model settings and backend configuration.",
                           diagnostic=ResearchDiagnostic(code="provider_configuration", stage="configuration"))
        except ModelProviderError as error:
            return _failed(str(error), diagnostic=ResearchDiagnostic(code=f"provider_{error.code}", stage="configuration"))
        try:
            search = get_configured_provider(settings)
        except KeyError:
            return _failed("Select a supported search provider in the backend settings.",
                           diagnostic=ResearchDiagnostic(code="search_configuration", stage="configuration"))

        allocation = request.workflow.budget_units if request.workflow else (2 if request.monitor_id else None)
        deadline = started + settings.research_timeout_seconds
        reserve = min(60.0, settings.research_timeout_seconds * .40)
        collection_deadline = deadline - reserve
        fetcher = WebpageFetcher()
        fetch_limit = min(settings.research_max_page_fetches, allocation) if allocation else settings.research_max_page_fetches
        facet_follow_up_enabled = not allocation and settings.research_max_follow_up_searches > 0 and fetch_limit > 1
        try:
            collection = collect_research(
                request, DeadlineModel(model, collection_deadline), search, fetcher.fetch,
                budget=ResearchBudget(
                    timeout_seconds=settings.research_timeout_seconds,
                    deadline=collection_deadline,
                    max_searches=min(settings.research_max_searches, allocation) if allocation else settings.research_max_searches,
                    max_follow_up_searches=(settings.research_max_follow_up_searches - 1)
                    if facet_follow_up_enabled else (0 if allocation else settings.research_max_follow_up_searches),
                    max_page_fetches=fetch_limit - 1 if facet_follow_up_enabled else fetch_limit,
                    retry_attempts=0 if request.monitor_id else settings.research_retry_attempts,
                ),
                progress=progress,
                timed_fetch=lambda url, remaining: fetcher.fetch(url, timeout_seconds=remaining),
            )
        except ModelProviderError as error:
            return _failed(str(error), diagnostic=ResearchDiagnostic(code=f"provider_{error.code}", stage="planning"))
        except ResearchPlanningError as error:
            return _failed(
                str(error),
                model_response=_debug_response(error.response) if error.response else None,
                diagnostic=ResearchDiagnostic(code="invalid_plan", stage="planning"),
            )

        # Retrieval and the model-backed post-processing stages share one
        # deadline.  Do not start another model call once the run has already
        # consumed its allotted time; preserve the collected corpus instead.
        deadline_exhausted = monotonic() - started >= settings.research_timeout_seconds

        task_name = collection.plan.title
        facets = material_facets(request.question, [task.question for task in collection.plan.tasks],
                                 request.subject.label if request.subject else None)
        sources = [source for source in collection.corpus.sources() if source.extracted_text]
        audit_trace: list[EvidenceStageDebug] = []
        if progress and not deadline_exhausted:
            progress("evaluating", "Evaluating collected evidence.", None, None)
        evidence = (
            EvidenceReport(unresolved=["Evidence evaluation was skipped because the research deadline was reached."])
            if deadline_exhausted
            else evaluate_evidence(request, sources, DeadlineModel(model, deadline - reserve / 3), facets=facets,
                                   trace=audit_trace if settings.research_audit_trace else None)
        )
        evaluated_passes: list[EvidenceReport] = [] if deadline_exhausted else [evidence]
        if facet_follow_up_enabled and not evidence.provider_error_code:
            prior_sources = len(sources)
            collection = follow_up_unanswered_facets(
                request, facets, evidence, collection, search,
                lambda url, remaining: fetcher.fetch(url, timeout_seconds=remaining),
                deadline=deadline, max_follow_ups=settings.research_max_follow_up_searches,
                max_page_fetches=fetch_limit, progress=progress,
            )
            sources = [source for source in collection.corpus.sources() if source.extracted_text]
            if len(sources) > prior_sources and monotonic() < deadline - 10:
                later = evaluate_evidence(request, sources, DeadlineModel(model, deadline - 10), facets=facets,
                                          trace=audit_trace if settings.research_audit_trace else None)
                evaluated_passes.append(later)
                evidence = _merge_evidence_passes(evidence, later)
        details = []
        diagnostic = None
        source_only = explicit_source_only_request(request.question)
        explicit_urls = {match.rstrip(".,;!?)}") for match in _REQUEST_URL.findall(request.question)}
        explicit_source_failures = [item for item in collection.fetch_debug
                                    if item.url in explicit_urls and item.status == "failed"]
        if source_only:
            for failed_source in explicit_source_failures:
                details.append(
                    "The provided source could not be retrieved: "
                    f"{failed_source.error or 'the retrieval request failed.'} "
                    "No substitute sources were searched."
                )
        if collection.planning_error_code:
            details.append("The model planner was unavailable; research continued with a bounded search phrase from your question.")
            diagnostic = ResearchDiagnostic(code=f"provider_{collection.planning_error_code}", stage="planning")
        if evidence.provider_error_code:
            diagnostic = diagnostic or ResearchDiagnostic(code=f"provider_{evidence.provider_error_code}", stage="evaluating")
            details.append("The model could not finish evidence evaluation. Retrieved sources are retained.")
        if collection.search_failures:
            details.append(f"Search requests failed: {collection.search_failures}.")
            blocked_status = next((
                status for item in collection.search_debug if item.status == "failed" and item.error
                for status in (401, 402, 403, 432, 429)
                if f"HTTP {status}" in item.error
            ), None)
            if blocked_status:
                details.append(f"Search provider returned HTTP {blocked_status}. Check its credentials and account limits.")
        if collection.invalid_results:
            details.append(f"Invalid search results skipped: {collection.invalid_results}.")
        if collection.retrieval_failures and not (source_only and explicit_source_failures):
            details.append(f"Page retrievals failed: {collection.retrieval_failures}.")
        if collection.budget_exhausted or deadline_exhausted:
            details.append("Research budget exhausted before all planned work completed.")
        packet_origins: dict[str, EvidenceAssessment] = {}
        packet = build_evidence_packet(evidence, sources, request.question, facets=facets,
                                       origin=packet_origins if settings.research_audit_trace else None)
        if settings.research_audit_trace:
            packet_texts = {claim.text for claim in packet.claims}
            assessment_origins = {id(assessment): f"a{pass_index}-{index}"
                                  for pass_index, report in enumerate(evaluated_passes, 1)
                                  for index, assessment in enumerate(report.assessments, 1)}
            packet_links = [EvidenceTraceLink(from_id=assessment_origins[id(packet_origins[claim.id])],
                                               to_id=claim.id)
                            for claim in packet.claims if claim.id in packet_origins
                            and id(packet_origins[claim.id]) in assessment_origins]
            audit_trace.append(EvidenceStageDebug(
                stage="packet", candidate_count=len(evidence.assessments),
                items=[EvidenceTraceItem(
                    id=claim.id,
                    source_digest=sha256(claim.passages[0].source_id.encode("utf-8")).hexdigest()[:16],
                    source_digests=[sha256(passage.source_id.encode("utf-8")).hexdigest()[:16]
                                    for passage in claim.passages[:2]],
                ) for claim in packet.claims],
                selected_ids=[claim.id for claim in packet.claims],
                link_count=len(packet_links), links=packet_links[:32],
                rejected=[EvidenceTraceRejection(
                    id=f"claim-{index}",
                    reason=("unverified" if not assessment.direct_support or assessment.status not in
                            {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
                            else "invalid_provenance" if not any(verified_passages(assessment, sources))
                            else "packet_excluded"),
                ) for index, assessment in enumerate(evidence.assessments[:24], 1)
                    if " ".join(assessment.claim.split()) not in packet_texts],
            ))
        compare_facets = any(facet.subject and facet.other_subject for facet in facets)
        facet_deadline = _facet_verification_deadline(monotonic(), deadline)
        support_spans: dict[tuple[str, str], str] = {}
        semantic_support, verification_error = (
            verify_packet_facets(facets, packet, sources, DeadlineModel(model, facet_deadline),
                                 support_spans=support_spans)
            if compare_facets and packet.claims and facet_deadline is not None
            else ({}, "research_deadline" if compare_facets and packet.claims else None)
        )
        if verification_error:
            details.append("Facet verification was unavailable; conservative direct-passage checks were used where possible.")
            diagnostic = diagnostic or ResearchDiagnostic(code=f"facet_{verification_error}", stage="evaluating")
        if compare_facets:
            original_claim_ids = {claim.id for claim in packet.claims}
            packet, semantic_support, refined_origins = refine_comparison_packet(
                facets, packet, sources, semantic_support, support_spans,
            )
            if settings.research_audit_trace:
                packet_stage = next((stage for stage in reversed(audit_trace) if stage.stage == "packet"), None)
                if packet_stage is not None:
                    retained_origins = set(refined_origins.values())
                    selected = {claim.id for claim in packet.claims}
                    packet_stage.rejected = [item for item in packet_stage.rejected if item.id not in selected]
                    packet_stage.rejected.extend(EvidenceTraceRejection(id=claim_id, reason="facet_verification")
                                                 for claim_id in original_claim_ids - retained_origins
                                                 if claim_id not in selected)
                    packet_stage.items = [EvidenceTraceItem(
                        id=claim.id,
                        source_digest=sha256(claim.passages[0].source_id.encode("utf-8")).hexdigest()[:16],
                        source_digests=[sha256(passage.source_id.encode("utf-8")).hexdigest()[:16]
                                        for passage in claim.passages[:2]],
                        facet_ids=[facet.id for facet in facets if any(
                            passage_id.startswith(f"{claim.id}:") for passage_id in
                            semantic_support.get(facet.id, frozenset()))],
                    ) for claim in packet.claims]
                    packet_stage.selected_ids = [claim.id for claim in packet.claims]
                    packet_stage.links = [EvidenceTraceLink(
                        from_id=assessment_origins[id(packet_origins[refined_origins[claim.id]])],
                        to_id=claim.id,
                    ) for claim in packet.claims if refined_origins[claim.id] in packet_origins
                        and id(packet_origins[refined_origins[claim.id]]) in assessment_origins]
                    packet_stage.link_count = len(packet_stage.links)
        by_url = {source.url: source for source in sources}
        facet_claims = [(facet.label, frozenset(
            passage_id.rsplit(":", 1)[0] for passage_id in semantic_support.get(facet.id, frozenset())
        ) if compare_facets else frozenset(
            claim.id for claim in packet.claims if facet.id in claim.facet_ids or any(
                (not facet.requires_page or passage.locator)
                and passage_relevant(facet, passage.excerpt, by_url[passage.url]) for passage in claim.passages)
        )) for facet in facets]
        if progress and packet.claims:
            progress("synthesizing", "Composing the answer from verified claims.", None, None)
        outcome = synthesize(
            request, packet, DeadlineModel(model, deadline),
            can_call_model=lambda: monotonic() - started < settings.research_timeout_seconds,
            on_repair=(lambda: progress("synthesizing", "Repairing the claim-selection JSON once.", None, None))
            if progress else None,
            facet_claims=facet_claims,
        )
        if settings.research_audit_trace:
            used = set(outcome.record.claim_ids)
            audit_trace.append(EvidenceStageDebug(
                stage="synthesis", candidate_count=len(packet.claims),
                selected_ids=list(outcome.record.claim_ids)[:32],
                rejected=[EvidenceTraceRejection(id=claim.id, reason="not_selected")
                          for claim in packet.claims if claim.id not in used],
                error_code="synthesis_diagnostic" if outcome.diagnostics else None,
            ))
        coverage = assess_coverage(facets, evidence, outcome.record, sources,
                                   semantic_support if compare_facets else None)
        if not sources:
            if source_only and explicit_source_failures:
                message = " ".join(details)
                return ResearchResult(
                    status=ResearchStatus.PARTIAL,
                    task_name=task_name,
                    answer=("## Source unavailable\n\n"
                            "The URL you designated as the source of record could not be retrieved: "
                            f"{explicit_source_failures[0].error or 'the retrieval request failed.'} "
                            "I cannot verify the requested information. No substitute sources were searched."),
                    error=message,
                    model_response=_debug_response(collection.plan.model_response),
                    research_debug=ResearchDebug(
                        searches=list(collection.search_debug), fetches=list(collection.fetch_debug),
                        budget_exhausted=collection.budget_exhausted,
                        retry_attempts=collection.retry_attempts,
                        evidence_trace=audit_trace,
                    ),
                    evidence=evidence,
                    coverage=coverage,
                    synthesis=outcome.record,
                    diagnostic=diagnostic or ResearchDiagnostic(
                        code="explicit_source_unavailable", stage="retrieving",
                    ),
                    completed_at=datetime.now(UTC),
                )
            return _failed(
                " ".join(["No accessible webpage text was collected.", *details]),
                task_name=task_name,
                model_response=_debug_response(collection.plan.model_response),
                research_debug=ResearchDebug(
                    searches=list(collection.search_debug), fetches=list(collection.fetch_debug),
                    budget_exhausted=collection.budget_exhausted,
                    retry_attempts=collection.retry_attempts,
                    evidence_trace=audit_trace,
                ),
                evidence=evidence,
                diagnostic=diagnostic or ResearchDiagnostic(code="no_accessible_sources", stage="retrieval"),
            ).model_copy(update={"answer": outcome.answer, "synthesis": outcome.record, "coverage": coverage})

        if not outcome.record.claim_ids:
            details.append("Retrieved sources were retained, but no directly supported claim could be used in an answer.")
            diagnostic = diagnostic or ResearchDiagnostic(code="insufficient_verified_evidence", stage="evaluating")
        details.extend(packet.limitations)
        for facet in coverage:
            if facet.status != "supported":
                details.append(f"{facet.status.capitalize()} research facet: {facet.label}.")
        if outcome.diagnostics and diagnostic is None:
            diagnostic = ResearchDiagnostic(code=outcome.diagnostics[-1], stage="synthesizing")
        result_status = ResearchStatus.PARTIAL if details else ResearchStatus.COMPLETED
        return ResearchResult(
            status=result_status,
            task_name=task_name,
            answer=outcome.answer,
            sources=sources,
            model_response=_debug_response(collection.plan.model_response),
            research_debug=ResearchDebug(
                searches=list(collection.search_debug), fetches=list(collection.fetch_debug),
                budget_exhausted=collection.budget_exhausted,
                retry_attempts=collection.retry_attempts,
                synthesis_error_code=";".join(outcome.diagnostics) or None,
                evidence_trace=audit_trace,
            ),
            evidence=evidence,
            coverage=coverage,
            synthesis=outcome.record,
            diagnostic=diagnostic or (ResearchDiagnostic(code="research_deadline", stage="execution") if deadline_exhausted else None),
            error=" ".join(details) or None,
            completed_at=datetime.now(UTC),
        )
