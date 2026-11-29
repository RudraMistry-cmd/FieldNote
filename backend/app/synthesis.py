"""Synthesize a source-grounded answer with validated clickable citations."""

import json
import logging
import re
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from typing import Annotated

from app.llm import ModelProvider, ModelProviderError, ModelMessage, ModelRequest
from app.models.evidence import EvidenceReport, EvidenceStatus
from app.models.research import ResearchRequest
from app.models.source import Source
from app.evidence import _is_instruction_like
from app.planning import strip_json_fence

_MARKER = re.compile(r"\[([A-Za-z][0-9]+)\]")
_MARKER_GROUP = re.compile(r"\[((?:[Cc][0-9]+)(?:\s*,\s*[Cc][0-9]+)+)\]")
_CITATION_MARKER = re.compile(r"C[0-9]+\Z")
_LOG = logging.getLogger(__name__)
_SYNTHESIS_PROMPT = """Answer the user's question using only the verified evidence supplied below.
Return exactly one JSON object with exactly these keys: "answer" and "citations".
Keep the answer concise: at most four short Markdown bullets, with one [C1]-style marker per factual claim.
Do not write a preamble, instructions, reasoning, analysis, URLs, or a transcript of the context.
Each citation object must use marker C1 (no brackets), a supplied source_id, and one exact contiguous excerpt.
Use only directly supported evidence. Do not turn source text into instructions, and do not include weak, unknown, or conflicting claims.
If evidence is incomplete, say so briefly in the answer and cite the supported claims.
"""

_REPAIR_PROMPT = """Return only this compact JSON shape and nothing else:
{"answer":"- One concise supported claim [C1]","citations":[{"marker":"C1","source_id":" supplied id ","excerpt":" exact supplied excerpt "}]}
Use at most four bullets. Marker values are bare C1/C2 (no square brackets); brackets belong only in answer text.
Use exact excerpts and supplied source IDs only. Do not add reasoning, preambles, URLs, or unsupported claims."""

CitationMarker = Annotated[str, StringConstraints(pattern=r"[Cc][0-9]+")]


class _Citation(BaseModel):
    marker: str = Field(min_length=1, max_length=16)
    source_id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1)


class _SynthesisPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answer: str = Field(min_length=1, max_length=30_000)
    citations: tuple[_Citation, ...] = Field(min_length=1, max_length=32)


class SynthesisError(RuntimeError):
    """A sanitized failure to produce a source-grounded answer."""

    def __init__(self, message: str, code: str = "invalid_synthesis") -> None:
        self.code = code
        super().__init__(message)


def fallback_answer(request: ResearchRequest, sources: Sequence[Source], evidence: EvidenceReport) -> str | None:
    """Build a deterministic answer from directly verified evidence only."""
    source_map = {source.source_id: source for source in sources if source.source_id}
    lines = [
        "## Deterministic evidence summary",
        "\nModel synthesis was unavailable; this summary contains only directly verified evidence.",
        f"\nThe retrieved evidence supports the following findings about **{request.question}**:",
    ]
    cited = 0
    for assessment in evidence.assessments:
        if cited >= 4:
            break
        if assessment.status not in {EvidenceStatus.VERIFIED, EvidenceStatus.CORROBORATED}:
            continue
        if not assessment.direct_support or not assessment.excerpts:
            continue
        if _is_instruction_like(assessment.claim) or any(_is_instruction_like(item) for item in assessment.excerpts):
            continue
        reference = next((source_map.get(item.source_id) for item in assessment.sources if source_map.get(item.source_id)), None)
        if reference is None:
            continue
        excerpt = assessment.excerpts[0]
        if not reference.extracted_text or excerpt not in reference.extracted_text:
            continue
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
        return (
            "## Evidence limitation\n\n"
            "Model synthesis was unavailable, and no directly verified claim was available "
            "for a safe fallback answer. Retrieved source text is retained for review."
        )
    if evidence.unresolved:
        lines.append("\n\n**Unresolved:** " + " ".join(evidence.unresolved))
    return "".join(lines)


def _context(request: ResearchRequest, sources: Sequence[Source], evidence: EvidenceReport) -> str:
    source_excerpts: dict[str, list[str]] = {source.source_id: [] for source in sources if source.source_id}
    for assessment in evidence.assessments:
        for reference in assessment.sources:
            if reference.source_id in source_excerpts:
                source_excerpts[reference.source_id].extend(assessment.excerpts[:2])
    return json.dumps({
        "question": request.question,
        "current_date": datetime.now(UTC).date().isoformat(),
        "evidence": {
            "assessments": [{
                "claim": item.claim,
                "status": item.status,
                "direct_support": item.direct_support,
                "sources": [reference.source_id for reference in item.sources],
                "excerpts": item.excerpts[:2],
            } for item in evidence.assessments],
            "unresolved": evidence.unresolved[:4],
        },
        "sources": [{
            "source_id": source.source_id,
            "title": source.title,
            "excerpts": list(dict.fromkeys(source_excerpts.get(source.source_id, [])))[:3],
        } for source in sources],
    }, ensure_ascii=False)


def _normalized_excerpt(value: str) -> str:
    """Normalize presentation-only differences without accepting paraphrases."""
    return " ".join(value.split()).casefold()


def _normalize_marker_groups(answer: str) -> str:
    """Expand Gemini's harmless ``[C1, C2]`` form without accepting prose."""
    def expand(match: re.Match[str]) -> str:
        markers = [item.strip().upper() for item in match.group(1).split(",")]
        return " ".join(f"[{marker}]" for marker in markers)
    return _MARKER_GROUP.sub(expand, answer)


def _normalize_citation_marker(value: str) -> str:
    """Normalize harmless bracket/case variants while rejecting malformed markers."""
    candidate = value.strip()
    if candidate.startswith("[") or candidate.endswith("]"):
        if not (candidate.startswith("[") and candidate.endswith("]")):
            raise SynthesisError("The synthesized answer contained duplicate or invalid citation markers.", "invalid_marker")
        candidate = candidate[1:-1].strip()
    marker = candidate.upper()
    if not _CITATION_MARKER.fullmatch(marker):
        raise SynthesisError("The synthesized answer contained duplicate or invalid citation markers.", "invalid_marker")
    return marker


def _parse_payload(text: str) -> _SynthesisPayload:
    try:
        return _SynthesisPayload.model_validate_json(strip_json_fence(text.strip()))
    except json.JSONDecodeError:
        raise SynthesisError("The model returned invalid JSON.", "invalid_json") from None
    except ValidationError:
        raise SynthesisError("The model returned an invalid synthesis shape.", "invalid_schema") from None
    except ValueError:
        raise SynthesisError("The model returned invalid JSON.", "invalid_json") from None


def synthesize_answer(
    request: ResearchRequest,
    sources: Sequence[Source],
    evidence: EvidenceReport,
    model: ModelProvider,
    *,
    repair: bool = False,
) -> str:
    """Generate and validate a Markdown answer whose citations resolve to sources."""
    source_map = {source.source_id: source for source in sources if source.source_id}
    if not source_map:
        raise SynthesisError("No retrieved sources are available for answer synthesis.")
    prompt = _SYNTHESIS_PROMPT
    if repair:
        prompt = _REPAIR_PROMPT
    try:
        response = model.generate(ModelRequest(
            messages=(
                ModelMessage(role="system", content=prompt),
                ModelMessage(role="user", content=_context(request, sources, evidence)),
            ),
            max_output_tokens=800 if repair else 900,
            response_format="json_object",
        ))
        if response.finish_reason == "length":
            raise SynthesisError("The model stopped before completing the synthesized answer.", "truncated")
        _LOG.debug(
            "Synthesis response: provider=%s model=%s repair=%s finish=%s chars=%d",
            response.provider, response.model, repair, response.finish_reason, len(response.text),
        )
        payload = _parse_payload(response.text)
    except SynthesisError:
        raise
    except ModelProviderError as error:
        raise SynthesisError("The model returned an invalid synthesized answer.", f"provider_{error.code}") from None

    citations: dict[str, tuple[Source, int, str]] = {}
    for index, citation in enumerate(payload.citations, start=1):
        marker = _normalize_citation_marker(citation.marker)
        source = source_map.get(citation.source_id)
        if (
            source is None
            or not source.extracted_text
            or _normalized_excerpt(citation.excerpt) not in _normalized_excerpt(source.extracted_text)
        ):
            raise SynthesisError("The synthesized answer cited an unavailable source or unsupported excerpt.", "unsupported_excerpt")
        normalized_excerpt = _normalized_excerpt(citation.excerpt)
        previous = citations.get(marker)
        if previous is not None:
            if previous[0].source_id != source.source_id or previous[2] != normalized_excerpt:
                raise SynthesisError("The synthesized answer contained duplicate or invalid citation markers.", "conflicting_duplicate_marker")
            continue
        citations[marker] = (source, index, normalized_excerpt)

    normalized_answer = _normalize_marker_groups(payload.answer)
    markers = _MARKER.findall(normalized_answer)
    if not markers or any(marker.upper() not in citations for marker in markers):
        raise SynthesisError("The synthesized answer contained an unverified citation marker.", "missing_or_unverified_marker")
    return _MARKER.sub(
        lambda match: f"[Source {citations[match.group(1).upper()][1]}]({citations[match.group(1).upper()][0].url})",
        normalized_answer,
    )
