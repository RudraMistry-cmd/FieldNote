import json

import pytest

from app.llm import ModelRequest, ModelResponse
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus
from app.models.research import ResearchRequest
from app.models.source import Source, SourcePage, SourceReference
from app.synthesis import SynthesisError, fallback_answer, synthesize_answer


class SynthesisModel:
    def __init__(self, payload: dict, finish_reason: str = "stop"):
        self.payload = payload
        self.finish_reason = finish_reason

    def generate(self, request: ModelRequest) -> ModelResponse:
        assert request.response_format == "json_object"
        text = self.payload["_raw"] if "_raw" in self.payload else json.dumps(self.payload)
        return ModelResponse(
            text=text, provider="test", model="test", finish_reason=self.finish_reason,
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


def test_synthesis_accepts_excerpt_with_whitespace_or_case_normalization():
    source = _source()
    model = SynthesisModel({
        "answer": "The service supports signed requests. [C1]",
        "citations": [{
            "marker": "C1", "source_id": "src-spec",
            "excerpt": "the service supports\nSIGNED requests.",
        }],
    })

    answer = synthesize_answer(
        ResearchRequest(question="Does it support signed requests?"),
        [source], EvidenceReport(), model,
    )

    assert "[Source 1](https://example.org/spec)" in answer


def test_synthesis_accepts_lowercase_citation_markers():
    answer = synthesize_answer(
        ResearchRequest(question="Does it support signed requests?"),
        [_source()], EvidenceReport(), SynthesisModel({
            "answer": "The service supports signed requests. [c1]",
            "citations": [{
                "marker": "c1", "source_id": "src-spec",
                "excerpt": "The service supports signed requests.",
            }],
        }),
    )
    assert "[Source 1](https://example.org/spec)" in answer


def test_synthesis_deduplicates_repeated_identical_citations():
    source = _source()
    model = SynthesisModel({
        "answer": "The service supports signed requests. [C1]",
        "citations": [
            {"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."},
            {"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."},
        ],
    })

    answer = synthesize_answer(
        ResearchRequest(question="Does it support signed requests?"),
        [source], EvidenceReport(), model,
    )

    assert answer.endswith("[Source 1](https://example.org/spec)")


def test_synthesis_rejects_conflicting_duplicate_citations():
    other = Source(
        url="https://example.org/other",
        source_id="src-other",
        title="Other specification",
        extracted_text="The service rejects unsigned requests.",
    )
    with pytest.raises(SynthesisError, match="duplicate"):
        synthesize_answer(
            ResearchRequest(question="Does it support signed requests?"),
            [_source(), other], EvidenceReport(), SynthesisModel({
                "answer": "The service supports signed requests. [C1]",
                "citations": [
                    {"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."},
                    {"marker": "c1", "source_id": "src-other", "excerpt": "The service rejects unsigned requests."},
                ],
            }),
        )


@pytest.mark.parametrize("payload", [
    {
        "answer": "Unsupported claim [C1]",
        "citations": [{"marker": "C1", "source_id": "src-spec", "excerpt": "Not in the page."}],
    },
    {
        "answer": "Uncited claim [C2]",
        "citations": [{"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."}],
    },
    {
        "answer": "Prose before JSON [C1]",
        "citations": [{"marker": "C1", "source_id": "src-spec", "excerpt": "The service supports signed requests."}],
        "_prose_prefix": True,
    },
])
def test_synthesis_rejects_unverified_or_unattached_citations(payload):
    if payload.pop("_prose_prefix", False):
        payload = {"_raw": "Here is an answer first. " + json.dumps(payload)}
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


def test_fallback_answer_preserves_pdf_page_for_table_evidence():
    source = Source(
        url="https://example.org/paper.pdf",
        source_id="src-pdf",
        title="Paper",
        extracted_text="Table 2 Transformer (big) 28.4 BLEU. Transformer (big) reports 28.4 BLEU.",
        pages=[SourcePage(page_number=8, text="Table 2 Transformer (big) 28.4 BLEU")],
    )
    evidence = EvidenceReport(assessments=[EvidenceAssessment(
        claim="Transformer (big) reports 28.4 BLEU.",
        status=EvidenceStatus.VERIFIED,
        sources=[SourceReference(url=source.url, source_id=source.source_id)],
        excerpts=["Transformer (big) reports 28.4 BLEU."],
        direct_support=True,
        independent_source_count=1,
        rationale="The table directly supports the claim.",
    )])

    answer = fallback_answer(ResearchRequest(question="What does Table 2 report?"), [source], evidence)

    assert answer is not None
    assert "(page 8)" in answer
