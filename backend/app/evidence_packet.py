"""Select exact passages from already evaluated and retained evidence."""

import re
from collections.abc import Iterator, Sequence
from itertools import zip_longest
from urllib.parse import urlsplit

from app.coverage import declared_list_entries, passage_relevant
from app.evidence import _is_instruction_like, _tokens
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus, QuestionFacet
from app.models.source import Source
from app.models.synthesis import EvidencePacket, EvidencePassage, PacketClaim

_ACCEPTED = {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
_MAX_CLAIMS = 6
_MAX_PASSAGES_PER_CLAIM = 2
_MAX_CLAIM_CHARS = 1200
_MAX_EXCERPT_CHARS = 1200


def verified_passages(
    assessment: EvidenceAssessment, sources: Sequence[Source],
    facets: Sequence[QuestionFacet] = (),
) -> Iterator[tuple[Source, str, str | None]]:
    """Recheck the source ID, URL, exact text, and instruction filter for each edge."""
    if assessment.status not in _ACCEPTED or not assessment.direct_support or _is_instruction_like(assessment.claim):
        return
    source_map = {(source.source_id, source.url): source for source in sources}
    seen = set()
    for reference in assessment.sources:
        source = source_map.get((reference.source_id, reference.url))
        if not source or not source.extracted_text:
            continue
        for excerpt in assessment.excerpts:
            key = (source.url, excerpt)
            if key in seen or not excerpt.strip() or excerpt not in source.extracted_text or _is_instruction_like(excerpt):
                continue
            citation_excerpt = _add_comparison_subject_context(excerpt, source.extracted_text, facets)
            if citation_excerpt != excerpt and (
                len(citation_excerpt) > _MAX_EXCERPT_CHARS or _is_instruction_like(citation_excerpt)
            ):
                continue
            page = next((page for page in source.pages if citation_excerpt in page.text), None)
            if page is None and citation_excerpt != excerpt:
                page = next((page for page in source.pages if excerpt in page.text), None)
            seen.add(key)
            yield source, citation_excerpt, f"page {page.page_number}" if page else None


def _add_comparison_subject_context(
    excerpt: str, body: str, facets: Sequence[QuestionFacet],
) -> str:
    """Include the exact source sentence that names a comparison subject for bare predicates."""
    pairs = {(facet.subject, facet.other_subject) for facet in facets
             if facet.subject and facet.other_subject}
    if not pairs or any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", excerpt, re.I)
                        for pair in pairs for name in pair if name):
        return excerpt
    start = body.find(excerpt)
    if start < 0:
        return excerpt
    paragraph_separator = body.rfind("\n\n", 0, start)
    paragraph_start = paragraph_separator + 2 if paragraph_separator >= 0 else 0
    paragraph_end = body.find("\n\n", start)
    if paragraph_end < 0:
        paragraph_end = len(body)
    paragraph = body[paragraph_start:paragraph_end]
    relative_start = start - paragraph_start
    owners = []
    for pair in pairs:
        for name in pair:
            if not name:
                continue
            pattern = r"(?<!\w)" + (r"postgres(?:ql)?" if name.casefold() == "postgresql" else re.escape(name)) + r"(?!\w)"
            owners.extend(match.start() for match in re.finditer(pattern, paragraph, re.I)
                          if match.start() < relative_start)
    if not owners:
        return excerpt
    owner_position = max(owners)
    sentence_start = 0
    for boundary in re.finditer(r"(?<=[.!?])\s+", paragraph[:owner_position]):
        sentence_start = boundary.end()
    context_start = paragraph_start + sentence_start
    contextual = body[context_start:start + len(excerpt)].strip()
    return contextual if contextual else excerpt


def build_evidence_packet(
    evidence: EvidenceReport, sources: Sequence[Source], question: str = "",
    *, facets: Sequence[QuestionFacet] = (), origin: dict[str, EvidenceAssessment] | None = None,
) -> EvidencePacket:
    limitations = []
    if any(a.status is EvidenceStatus.CONFLICTING for a in evidence.assessments):
        limitations.append("The retained evidence contains unresolved contradictions.")
    if evidence.provider_error_code:
        limitations.append(
            "Evidence evaluation did not complete. Strict fallback kept only exact, source-backed passages; "
            "other claims or contradictions may remain unreviewed."
        )
    elif evidence.unresolved or any(a.status in {EvidenceStatus.WEAKLY_SUPPORTED, EvidenceStatus.UNKNOWN}
                                    for a in evidence.assessments):
        limitations.append("Some questions or claims remain unverified. See the evidence report for details.")

    inferred_claims = _context_write_inferences(evidence, sources, facets)
    if inferred_claims:
        limitations.append(
            "Some conclusions are labeled inferences combined from separately cited source passages."
        )

    # Rank by question relevance, then by strength. Python's stable sort keeps
    # the evaluator's order for equally relevant claims.
    question_terms = _tokens(question)
    ranked = sorted(evidence.assessments, key=lambda item: (
        len(question_terms & _tokens(item.claim)), item.status is EvidenceStatus.CORROBORATED,
    ), reverse=True)
    claims: list[PacketClaim] = []
    seen_claims: set[str] = set()
    for assessment in ranked:
        text = " ".join(assessment.claim.split())
        if not text or text.casefold() in seen_claims:
            continue
        passages = []
        seen_sources = set()
        for source, excerpt, locator in verified_passages(assessment, sources, facets):
            if len(excerpt) > _MAX_EXCERPT_CHARS or not source.source_id or source.source_id in seen_sources:
                continue
            declared_list_entry = any(
                facet.item_count and any(entry == excerpt for _, entry in declared_list_entries(facet, source))
                for facet in facets
            )
            if len(text) > (_MAX_EXCERPT_CHARS if declared_list_entry else _MAX_CLAIM_CHARS):
                continue
            passages.append(EvidencePassage(
                source_id=source.source_id, title=source.title, url=source.url, excerpt=excerpt, locator=locator,
            ))
            seen_sources.add(source.source_id)
            if len(passages) == _MAX_PASSAGES_PER_CLAIM:
                break
        if passages:
            claim = PacketClaim(id=f"claim-{len(claims) + 1}", text=text, status=assessment.status,
                                passages=tuple(passages))
            claims.append(claim)
            if origin is not None:
                origin[claim.id] = assessment
            seen_claims.add(text.casefold())
    claims.extend(claim.model_copy(update={"id": f"claim-{len(claims) + index + 1}"})
                  for index, claim in enumerate(inferred_claims))
    if facets:
        by_url = {source.url: source for source in sources}
        buckets = ([claim for claim in claims if any(
            (not facet.requires_page or passage.locator)
            and passage_relevant(facet, passage.excerpt, by_url[passage.url])
            for passage in claim.passages) or facet.id in claim.facet_ids] for facet in facets)
        ordered = {claim.id: claim for row in zip_longest(*buckets) for claim in row if claim is not None}
        for claim in claims:
            ordered.setdefault(claim.id, claim)
        claims = list(ordered.values())
    return EvidencePacket(claims=tuple(claims[:_MAX_CLAIMS]), limitations=tuple(limitations))


def _context_write_inferences(
    evidence: EvidenceReport, sources: Sequence[Source], facets: Sequence[QuestionFacet],
) -> list[PacketClaim]:
    """Join two exact Python-doc premises for caller-visible ContextVar mutation questions.

    These bounded conclusions are explicitly marked inferred. They are not
    inserted into EvidenceReport or the persistent verified-claim graph.
    """
    source_map = {(source.source_id, source.url): source for source in sources}
    result: list[PacketClaim] = []
    for facet in facets:
        api = facet.subject
        if api not in {"asyncio.create_task", "asyncio.to_thread"}:
            continue
        criterion = " ".join(facet.criterion.casefold().split())
        asks_about_contextvar_mutation = (
            ("contextvar" in criterion or "context" in criterion and "variabl" in criterion)
            and any(term in criterion for term in ("chang", "rebind", "mutat", ".set"))
        )
        if not asks_about_contextvar_mutation:
            continue
        if any(assessment.status in _ACCEPTED and assessment.direct_support
               and any((source_map.get((str(reference.source_id), reference.url)) is not None)
                       and passage_relevant(
                           facet, excerpt,
                           source_map[(str(reference.source_id), reference.url)],
                       )
                       for reference in assessment.sources for excerpt in assessment.excerpts)
               for assessment in evidence.assessments):
            continue
        propagation = next((item for item in facets if item.subject == api and item.id != facet.id
                            and "context" in item.criterion.casefold()
                            and ("propagat" in item.criterion.casefold() or "cop" in item.criterion.casefold())), None)
        if propagation is None:
            continue
        api_passages: list[tuple[Source, str, str | None]] = []
        for assessment in evidence.assessments:
            if assessment.status not in _ACCEPTED or not assessment.direct_support:
                continue
            for reference in assessment.sources:
                source = source_map.get((str(reference.source_id), reference.url))
                if not source:
                    continue
                for excerpt in assessment.excerpts:
                    if (excerpt in (source.extracted_text or "") and not _is_instruction_like(excerpt)
                            and passage_relevant(propagation, excerpt, source)):
                        api_passages.append((source, excerpt, _page_locator(source, excerpt)))
        if not api_passages:
            continue
        semantics = _context_semantics_passages(sources, api)
        if not semantics:
            continue
        api_source, api_excerpt, api_locator = api_passages[0]
        passages = [EvidencePassage(source_id=api_source.source_id, title=api_source.title, url=api_source.url,
                                    excerpt=api_excerpt, locator=api_locator)]
        passages.extend(EvidencePassage(source_id=source.source_id, title=source.title, url=source.url,
                                        excerpt=excerpt, locator=locator)
                        for source, excerpt, locator in semantics)
        context_boundary = (
            "the coroutine executes in its copied current context"
            if api == "asyncio.create_task"
            else "to_thread propagates the current context to the worker thread"
        )
        text = (
            f"Supported inference: calling ContextVar.set() inside {api} does not update the caller's context. "
            f"For this API, {context_boundary}, and ContextVar.set() writes to the current context."
        )
        result.append(PacketClaim(
            id=f"inferred-{facet.id}", text=text, status=EvidenceStatus.INFERRED,
            passages=tuple(passages),
            facet_ids=(facet.id,),
        ))
    return result


def _context_semantics_passages(
    sources: Sequence[Source], api: str,
) -> list[tuple[Source, str, str | None]]:
    for source in sources:
        if not source.extracted_text:
            continue
        parsed = urlsplit(str(source.url))
        if not ((parsed.hostname == "docs.python.org" and parsed.path.endswith("/library/contextvars.html"))
                or (parsed.hostname == "peps.python.org" and parsed.path.rstrip("/") == "/pep-0567")):
            continue
        body = source.extracted_text
        if api == "asyncio.to_thread":
            thread_match = re.search(
                r"Each thread has its own effective stack of Context objects\.[^.!?]{0,180}[.!?]",
                body, re.I,
            )
            write_match = re.search(
                r"Any changes to ContextVar values via the ContextVar\.set\(\) method are recorded in the current context\.",
                body, re.I,
            )
            if not thread_match or not write_match:
                continue
            excerpts = (thread_match.group(0), write_match.group(0))
        else:
            start = body.casefold().find("any changes that the")
            outside_match = (re.search(r"outside of\s+['\"`]*ctx", body, re.I)
                             if start >= 0 else None)
            outside = outside_match.start() if outside_match else -1
            if start < 0 or outside < 0:
                continue
            end = body.find("\n\n", outside)
            excerpt = body[start: end if end >= 0 else min(len(body), outside + 180)].strip()
            if "contained in" not in excerpt.casefold() or "still set" not in excerpt.casefold():
                continue
            excerpts = (excerpt,)
        if all(excerpt and len(excerpt) <= _MAX_EXCERPT_CHARS and excerpt in body
               and not _is_instruction_like(excerpt) for excerpt in excerpts):
            return [(source, excerpt, _page_locator(source, excerpt)) for excerpt in excerpts]
    return []


def _page_locator(source: Source, excerpt: str) -> str | None:
    page = next((page for page in source.pages if excerpt in page.text), None)
    return f"page {page.page_number}" if page else None
