import json

import pytest

from app.llm import ModelRequest, ModelResponse
from app.models.evidence import EvidenceReport
from app.models.research import ResearchRequest
from app.models.source import Source
from app.synthesis import SynthesisError, synthesize_answer


class SynthesisModel:
    def __init__(self, payload: dict, finish_reason: str = "stop"):
        self.payload = payload
        self.finish_reason = finish_reason

    def generate(self, request: ModelRequest) -> ModelResponse:
        assert request.response_format == "json_object"
        return ModelResponse(
            text=json.dumps(self.payload), provider="test", model="test", finish_reason=self.finish_reason,
        )


def _source() -> Source:
    return Source(
        url="https://example.org/spec",
        source_id="src-spec",
        title="Specification",
        extracted_text="The service supports signed requests.",
    )


def test_synthesis_replaces_valid_markers_with_clickable_source_links():
    source = _source()
    model = SynthesisModel({
        "answer": "The service supports signed requests. [C1]",
        "citations": [{
            "marker": "C1", "source_id": "src-spec",
            "excerpt": "The service supports signed requests.",
        }],
    })

    answer = synthesize_answer(
        ResearchRequest(question="Does it support signed requests?"),
        [source], EvidenceReport(), model,
    )

    assert answer == "The service supports signed requests. [Source 1](https://example.org/spec)"


@pytest.mark.parametrize("payload", [
    {
        "answer": "Unsupported claim [C1]",
        "citations": [{"marker": "C1", "source_id": "src-spec", "excerpt": "Not in the page."}],
    },
    {
        "answer": "Uncited claim [C2]",
        "citations": [{"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."}],
    },
])
def test_synthesis_rejects_unverified_or_unattached_citations(payload):
    with pytest.raises(SynthesisError):
        synthesize_answer(
            ResearchRequest(question="Does it support signed requests?"),
            [_source()], EvidenceReport(), SynthesisModel(payload),
        )


def test_synthesis_rejects_truncated_completion():
    model = SynthesisModel({}, finish_reason="length")

    with pytest.raises(SynthesisError, match="stopped"):
        synthesize_answer(
            ResearchRequest(question="Does it support signed requests?"),
            [_source()], EvidenceReport(), model,
        )
