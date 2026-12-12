import base64

import pytest
from pydantic import ValidationError

from app.attachments import attachment_to_source
from app.llm.base import ModelResponse
from app.models.findings import Finding
from app.models.research import AttachmentInput, ResearchRequest
from app.models.source import Source
from app.evidence import assess_findings
from app.models.evidence import EvidenceStatus


def test_text_attachment_becomes_local_source_with_provenance():
    attachment = AttachmentInput(kind="file", name="notes.txt", mime_type="text/plain",
                                 content_text="The report names three stages of the process.")
    source = attachment_to_source(attachment, 1)
    assert source is not None
    assert source.source_kind == "user_attachment"
    assert source.extraction_method == "plain_text"
    assert source.url.host == "attachment.fieldnote.invalid"
    assert source.extracted_text == attachment.content_text


def test_pdf_attachment_rejects_non_pdf_bytes():
    attachment = AttachmentInput(kind="file", name="fake.pdf", mime_type="application/pdf",
                                 data_base64=base64.b64encode(b"not a PDF").decode())
    assert attachment_to_source(attachment, 1) is None


def test_image_attachment_is_only_a_source_after_successful_vision_transcription():
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 16).decode()
    attachment = AttachmentInput(kind="image", name="diagram.png", mime_type="image/png", data_base64=png)

    class VisionModel:
        def generate(self, request):
            assert request.messages[0].image_data_urls[0].startswith("data:image/png;base64,")
            return ModelResponse(text="The diagram labels stage one as collection.", provider="test",
                                 model="vision-fixture", finish_reason="stop")

    source = attachment_to_source(attachment, 1, question="What does the diagram show?", model=VisionModel())
    assert source is not None
    assert source.extraction_method == "vision_ocr"
    assert "stage one" in source.extracted_text


def test_failed_image_transcription_is_not_fabricated_as_evidence():
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 16).decode()
    attachment = AttachmentInput(kind="image", name="diagram.png", mime_type="image/png", data_base64=png)

    class FailedModel:
        def generate(self, _request):
            raise RuntimeError("model unavailable")

    assert attachment_to_source(attachment, 1, model=FailedModel()) is None


def test_vision_transcription_cannot_be_marked_as_directly_verified_evidence():
    source = Source(
        source_id="image-source", url="https://attachment.fieldnote.invalid/1-image.png",
        title="Attached image: image.png", extracted_text="The chart says revenue doubled.",
        source_kind="user_attachment", extraction_method="vision_ocr",
    )
    report = assess_findings(Finding(
        text="Revenue doubled.", sources=[{"url": source.url, "source_id": source.source_id}],
        excerpt="The chart says revenue doubled.",
    ), [source], request=ResearchRequest(question="What does the image say?"))
    assert report.assessments[0].status is EvidenceStatus.WEAKLY_SUPPORTED
    assert report.assessments[0].direct_support is False


def test_attachment_payloads_have_per_item_and_aggregate_limits():
    with pytest.raises(ValidationError):
        AttachmentInput(kind="image", name="bad.svg", mime_type="image/svg+xml", data_base64="AAAA")
    item = AttachmentInput(kind="file", name="notes.txt", mime_type="text/plain", content_text="x" * 120_000)
    with pytest.raises(ValidationError):
        ResearchRequest(question="Summarize these files", attachments=(item, item, item))


@pytest.mark.parametrize("url", [
    "https://user:password@example.org/report",
    "https://example.org/report?access_token=private",
    "https://example.org/report?api_key=private",
])
def test_link_attachments_reject_embedded_credentials(url):
    with pytest.raises(ValidationError):
        AttachmentInput(kind="link", name="private link", url=url)
