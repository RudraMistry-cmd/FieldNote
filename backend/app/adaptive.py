"""Generate bounded follow-up searches when the first evidence pass has gaps."""

import json
from collections.abc import Iterable
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator

from app.llm import ModelMessage, ModelProvider, ModelProviderError, ModelRequest
from app.models.research import ResearchRequest
from app.planning import _URL, _distinct, _key, strip_json_fence
from app.subjects import valid_subject_query

_FOLLOW_UP_PROMPT = """Generate a small set of follow-up web search phrases for the user's research question.
Return one JSON object with one key, "queries", whose value is an array of 1 to 4 search phrases.
Only address the unanswered gaps listed below. Do not repeat an existing query.
Use search phrases, never URLs, links, or answers. Return plain JSON without a Markdown code fence.
"""

FollowUpPhrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]


class _FollowUpQueries(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    queries: tuple[FollowUpPhrase, ...] = Field(min_length=1, max_length=4)

    @field_validator("queries")
    @classmethod
    def require_search_phrases(cls, queries: tuple[str, ...]) -> tuple[str, ...]:
        if any(_URL.search(query) for query in queries):
            raise ValueError("Use search phrases instead of direct links.")
        return queries


def generate_follow_up_queries(
    request: ResearchRequest,
    provider: ModelProvider,
    existing_queries: Iterable[str],
    gaps: Iterable[str],
) -> tuple[str, ...]:
    """Ask the configured model for bounded, non-redundant follow-up phrases.

    A malformed or unavailable follow-up completion is non-fatal: the initial
    evidence collection remains useful and the caller can report that no
    additional searches were available.
    """
    existing = tuple(existing_queries)
    unanswered = tuple(gaps)
    if not unanswered:
        return ()
    try:
        response = provider.generate(ModelRequest(
            messages=(
                ModelMessage(role="system", content=_FOLLOW_UP_PROMPT),
                ModelMessage(role="user", content=json.dumps({
                    "question": request.question,
                    **({"required_subject": request.subject.label} if request.subject else {}),
                    "existing_queries": existing,
                    "unanswered_gaps": unanswered,
                }, ensure_ascii=False)),
            ),
            max_output_tokens=600,
            response_format="json_object",
        ))
        if response.finish_reason == "length":
            return ()
        generated = _FollowUpQueries.model_validate_json(strip_json_fence(response.text.strip()))
    except (ModelProviderError, ValidationError, ValueError):
        return _fallback_follow_ups(existing, unanswered)
    known = {_key(query) for query in existing}
    follow_ups = _distinct(query for query in generated.queries if _key(query) not in known and (
        not request.subject or valid_subject_query(query, request.subject)
    ))[:4]
    return follow_ups or _fallback_follow_ups(existing, unanswered)


def _fallback_follow_ups(existing: tuple[str, ...], gaps: tuple[str, ...]) -> tuple[str, ...]:
    """Keep adaptive research useful when a follow-up completion is unusable."""
    known = {_key(query) for query in existing}
    candidates = (
        f"{gap} official documentation" for gap in gaps
    )
    return _distinct(
        query for query in candidates if _key(query) not in known
    )[:4]
