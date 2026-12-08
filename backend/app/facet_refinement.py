"""Reduce comparison findings to exact, attributed source substrings."""

import re
from collections.abc import Sequence

from app.comparison import _name, attributed_predicates
from app.evidence import _is_instruction_like
from app.models.evidence import EvidenceStatus, QuestionFacet
from app.models.source import Source
from app.models.synthesis import EvidencePacket, PacketClaim


_BOUNDARY = re.compile(r"(?<=[.!?])\s+|\n\s*\n|;\s+")
_MAX_CLAIMS = 6
_MAX_CLAIM_CHARS = 360


def _exact_span(excerpt: str, predicate: str, subject: str, other: str) -> str | None:
    """Include the owning subject where present, never neighboring rows or sentences."""
    if not predicate or excerpt.count(predicate) != 1:
        return None
    start = excerpt.index(predicate)
    breaks = list(_BOUNDARY.finditer(excerpt, 0, start))
    boundary_match = breaks[-1] if breaks else None
    boundary = boundary_match.end() if boundary_match else 0
    subjects = list(_name(subject).finditer(excerpt, boundary, start))
    if subjects:
        span = excerpt[subjects[-1].start():start + len(predicate)]
    else:
        # A same-paragraph pronoun can be attributed during facet verification,
        # but a standalone citation to "It ..." loses the named owner. Carry
        # only the immediately preceding sentence when it names this subject
        # and does not mention the competing subject.
        prior_boundary = max((match.end() for match in _BOUNDARY.finditer(
            excerpt, 0, boundary_match.start() if boundary_match else 0,
        )), default=0)
        prior_end = boundary_match.start() if boundary_match else boundary
        prior_subjects = list(_name(subject).finditer(excerpt, prior_boundary, prior_end))
        prior_sentence = excerpt[prior_boundary:prior_end]
        if (len(prior_subjects) == 1 and not _name(other).search(prior_sentence)
                and not _name(other).search(excerpt[boundary:start])):
            span = excerpt[prior_subjects[0].start():start + len(predicate)]
        else:
            span = predicate
    span = span.strip()
    if (not span or len(span) > _MAX_CLAIM_CHARS or "\n\n" in span
            or _is_instruction_like(span)):
        return None
    return span


def refine_comparison_packet(
    facets: Sequence[QuestionFacet], packet: EvidencePacket, sources: Sequence[Source],
    support: dict[str, frozenset[str]], support_spans: dict[tuple[str, str], str],
) -> tuple[EvidencePacket, dict[str, frozenset[str]], dict[str, str]]:
    """Return a bounded packet, remapped facet edges, and new-to-original claim IDs."""
    by_id: dict[str, Source] = {}
    duplicates: set[str] = set()
    for source in sources:
        if source.source_id in by_id:
            duplicates.add(source.source_id)
        elif source.source_id:
            by_id[source.source_id] = source
    passages = {f"{claim.id}:{index}": (claim, passage)
                for claim in packet.claims for index, passage in enumerate(claim.passages, 1)}
    claims: list[PacketClaim] = []
    remapped: dict[str, set[str]] = {}
    origin: dict[str, str] = {}
    reused: dict[tuple[str, str], str] = {}
    for facet in facets:
        if not facet.subject or not facet.other_subject:
            continue
        for passage_id in sorted(support.get(facet.id, frozenset())):
            pair = passages.get(passage_id)
            predicate = support_spans.get((facet.id, passage_id))
            if pair is None or predicate is None:
                continue
            original, passage = pair
            source = by_id.get(passage.source_id)
            if (original.status not in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}
                    or source is None or passage.source_id in duplicates or source.url != passage.url
                    or passage.excerpt not in (source.extracted_text or "")):
                continue
            predicates = attributed_predicates(
                passage.excerpt, facet.subject, facet.other_subject,
                f"{source.title} {source.url.path}",
            )
            if not any(predicate in owned or owned.split(",", 1)[0].strip() in predicate
                       for owned in predicates):
                continue
            span = _exact_span(passage.excerpt, predicate, facet.subject, facet.other_subject)
            if not span or span not in source.extracted_text:
                continue
            # Distinct assessments can collapse to the same exact verified
            # source sentence. Keep one rendered claim/citation for that
            # source span while preserving every facet edge to it.
            key = (passage.source_id, span)
            if key not in reused:
                if len(claims) >= _MAX_CLAIMS:
                    continue
                claim_id = f"claim-{len(claims) + 1}"
                claims.append(PacketClaim(
                    id=claim_id, text=span, status=original.status,
                    passages=(passage.model_copy(update={"excerpt": span}),),
                ))
                origin[claim_id] = original.id
                reused[key] = claim_id
            remapped.setdefault(facet.id, set()).add(f"{reused[key]}:1")
    return (packet.model_copy(update={"claims": tuple(claims)}),
            {key: frozenset(value) for key, value in remapped.items()}, origin)
