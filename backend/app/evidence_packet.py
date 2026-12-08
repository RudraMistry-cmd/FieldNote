"""Select exact passages from already evaluated and retained evidence."""

from collections.abc import Iterator, Sequence
from itertools import zip_longest

from app.coverage import declared_list_entries, passage_relevant
from app.evidence import _is_instruction_like, _tokens
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus, QuestionFacet
from app.models.source import Source
from app.models.synthesis import EvidencePacket, EvidencePassage, PacketClaim

_ACCEPTED = {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
_MAX_CLAIMS = 6
_MAX_PASSAGES_PER_CLAIM = 2
_MAX_CLAIM_CHARS = 360
_MAX_EXCERPT_CHARS = 900


def verified_passages(
    assessment: EvidenceAssessment, sources: Sequence[Source],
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
            page = next((page for page in source.pages if excerpt in page.text), None)
            seen.add(key)
            yield source, excerpt, f"page {page.page_number}" if page else None


def build_evidence_packet(
    evidence: EvidenceReport, sources: Sequence[Source], question: str = "",
    *, facets: Sequence[QuestionFacet] = (), origin: dict[str, EvidenceAssessment] | None = None,
) -> EvidencePacket:
    limitations = []
    if any(a.status is EvidenceStatus.CONFLICTING for a in evidence.assessments):
        limitations.append("The retained evidence contains unresolved contradictions.")
    if evidence.unresolved or any(a.status in {EvidenceStatus.WEAKLY_SUPPORTED, EvidenceStatus.UNKNOWN}
                                  for a in evidence.assessments):
        limitations.append("Some questions or claims remain unverified. See the evidence report for details.")
    if evidence.provider_error_code:
        limitations.append("Evidence evaluation did not complete.")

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
        for source, excerpt, locator in verified_passages(assessment, sources):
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
    if facets:
        by_url = {source.url: source for source in sources}
        buckets = ([claim for claim in claims if any(
            (not facet.requires_page or passage.locator)
            and passage_relevant(facet, passage.excerpt, by_url[passage.url])
            for passage in claim.passages)] for facet in facets)
        ordered = {claim.id: claim for row in zip_longest(*buckets) for claim in row if claim is not None}
        for claim in claims:
            ordered.setdefault(claim.id, claim)
        claims = list(ordered.values())
    return EvidencePacket(claims=tuple(claims[:_MAX_CLAIMS]), limitations=tuple(limitations))
