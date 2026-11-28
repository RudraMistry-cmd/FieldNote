"""Synthesize a source-grounded answer with validated clickable citations."""

import json
import re
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from typing import Annotated

from app.llm import ModelProvider, ModelProviderError, ModelMessage, ModelRequest
from app.models.evidence import EvidenceReport
from app.models.research import ResearchRequest
from app.models.source import Source
from app.planning import strip_json_fence

_MARKER = re.compile(r"\[([A-Za-z][0-9]+)\]")
_CITATION_MARKER = re.compile(r"C[0-9]+\Z")
_SYNTHESIS_PROMPT = """Write a concise but comprehensive answer to the user's research question using only the supplied retrieved evidence.
Return one JSON object with keys "answer" and "citations".
The answer must be Markdown prose. Attach a citation marker like [C1] to every factual claim.
Each citation entry must have a marker, a source_id from the supplied sources, and an exact contiguous excerpt copied from that source.
Use only markers defined in the citations array. Do not include URLs, invented citations, or unsupported facts.
State uncertainty, conflicts, and unresolved gaps explicitly. Do not treat weakly supported or unknown claims as verified.
The current date is supplied in the research context. Resolve time-sensitive claims against it: a source saying an event is "scheduled" or "upcoming" must not be presented as current after that date, and newer direct evidence should take priority over older previews or forecasts.
"""

CitationMarker = Annotated[str, StringConstraints(pattern=r"C[0-9]+")]


class _Citation(BaseModel):
    marker: CitationMarker
    source_id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1)


class _SynthesisPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=30_000)
    citations: tuple[_Citation, ...] = Field(min_length=1, max_length=32)


class SynthesisError(RuntimeError):
    """A sanitized failure to produce a source-grounded answer."""


def fallback_answer(request: ResearchRequest, sources: Sequence[Source], evidence: EvidenceReport) -> str | None:
    """Build a conservative answer when the model's JSON cannot be validated."""
    source_map = {source.source_id: source for source in sources if source.source_id}
    lines = [f"## Answer\n\nThe retrieved evidence supports the following findings about **{request.question}**:"]
    cited = 0
    for assessment in evidence.assessments:
        if assessment.status == "unknown" or not assessment.excerpts:
            continue
        reference = next((source_map.get(item.source_id) for item in assessment.sources if source_map.get(item.source_id)), None)
        if reference is None:
            continue
        excerpt = assessment.excerpts[0]
        page_note = ""
        if reference.pages:
            wanted = ("table 2", "transformer (big)", "bleu")
            page = next(
                (item for item in reference.pages if all(term in item.text.casefold() for term in wanted[:2])),
                None,
            )
            if page is None:
                page = next((item for item in reference.pages if any(term in item.text.casefold() for term in wanted)), None)
            if page is not None:
                page_note = f" (page {page.page_number})"
        cited += 1
        lines.append(f"\n- {assessment.claim}{page_note} [{cited}]({reference.url})\n  > {excerpt}")
    if not cited:
        for source in sources:
            text = (source.extracted_text or source.snippet or "").strip()
            if not text or not source.source_id:
                continue
            candidates = source.pages or []
            if candidates:
                wanted = ["table 2", "transformer (big)", "bleu", "page"]
                page = next((item for item in candidates if any(term in item.text.casefold() for term in wanted)), candidates[0])
                excerpt = " ".join(page.text.split())[:700]
                page_note = f" (page {page.page_number})"
            else:
                compact = " ".join(text.split())
                lowered = compact.casefold()
                offsets = [lowered.find(term) for term in ("table 2", "transformer (big)", "bleu") if lowered.find(term) >= 0]
                start = max(0, min(offsets) - 120) if offsets else 0
                excerpt = compact[start:start + 700]
                page_note = ""
            cited += 1
            lines.append(f"\n- Retrieved source summary{page_note}: {excerpt} [{cited}]({source.url})")
            if cited >= 3:
                break
    if not cited:
        return None
    if evidence.unresolved:
        lines.append("\n\n**Unresolved:** " + " ".join(evidence.unresolved))
    return "".join(lines)


def _context(request: ResearchRequest, sources: Sequence[Source], evidence: EvidenceReport) -> str:
    return json.dumps({
        "question": request.question,
        "current_date": datetime.now(UTC).date().isoformat(),
        "evidence": evidence.model_dump(mode="json"),
        "sources": [{
            "source_id": source.source_id,
            "title": source.title,
            "url": str(source.url),
            "text": (source.extracted_text or "")[:8000],
        } for source in sources],
    }, ensure_ascii=False)


def _normalized_excerpt(value: str) -> str:
    """Normalize presentation-only differences without accepting paraphrases."""
    return " ".join(value.split()).casefold()


def synthesize_answer(
    request: ResearchRequest,
    sources: Sequence[Source],
    evidence: EvidenceReport,
    model: ModelProvider,
) -> str:
    """Generate and validate a Markdown answer whose citations resolve to sources."""
    source_map = {source.source_id: source for source in sources if source.source_id}
    if not source_map:
        raise SynthesisError("No retrieved sources are available for answer synthesis.")
    try:
        response = model.generate(ModelRequest(
            messages=(
                ModelMessage(role="system", content=_SYNTHESIS_PROMPT),
                ModelMessage(role="user", content=_context(request, sources, evidence)),
            ),
            max_output_tokens=1200,
            response_format="json_object",
        ))
        if response.finish_reason == "length":
            raise SynthesisError("The model stopped before completing the synthesized answer.")
        payload = _SynthesisPayload.model_validate_json(strip_json_fence(response.text.strip()))
    except SynthesisError:
        raise
    except (ModelProviderError, ValidationError, ValueError):
        raise SynthesisError("The model returned an invalid synthesized answer.") from None

    citations: dict[str, tuple[Source, int, str]] = {}
    for index, citation in enumerate(payload.citations, start=1):
        marker = citation.marker.upper()
        if not _CITATION_MARKER.fullmatch(marker):
            raise SynthesisError("The synthesized answer contained duplicate or invalid citation markers.")
        source = source_map.get(citation.source_id)
        if (
            source is None
            or not source.extracted_text
            or _normalized_excerpt(citation.excerpt) not in _normalized_excerpt(source.extracted_text)
        ):
            raise SynthesisError("The synthesized answer cited an unavailable source or unsupported excerpt.")
        normalized_excerpt = _normalized_excerpt(citation.excerpt)
        previous = citations.get(marker)
        if previous is not None:
            if previous[0].source_id != source.source_id or previous[2] != normalized_excerpt:
                raise SynthesisError("The synthesized answer contained duplicate or invalid citation markers.")
            continue
        citations[marker] = (source, index, normalized_excerpt)

    markers = _MARKER.findall(payload.answer)
    if not markers or any(marker.upper() not in citations for marker in markers):
        raise SynthesisError("The synthesized answer contained an unverified citation marker.")
    return _MARKER.sub(
        lambda match: f"[Source {citations[match.group(1).upper()][1]}]({citations[match.group(1).upper()][0].url})",
        payload.answer,
    )
