from datetime import UTC, datetime
from enum import Enum
import re
from typing import Annotated, Literal
from uuid import UUID
from urllib.parse import parse_qsl, urlsplit

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator, model_validator

from app.models.findings import Finding
from app.models.evidence import EvidenceReport, QuestionFacet
from app.models.source import Source
from app.models.context import ConversationContext
from app.models.synthesis import SynthesisRecord
from app.subjects import ResearchSubject


class ResearchStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class WorkflowResearchScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: UUID
    task_id: UUID
    role: str
    objective: str
    scope: str
    source_types: tuple[str, ...] = ()
    budget_units: int = Field(ge=1)


class ResearchDiagnostic(BaseModel):
    code: str
    stage: str


class AttachmentInput(BaseModel):
    """Bounded user supplied text, document, image, or public URL."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    kind: Literal["file", "image", "link"]
    name: str = Field(min_length=1, max_length=160)
    mime_type: str | None = Field(default=None, max_length=120)
    size_bytes: int | None = Field(default=None, ge=0, le=4_194_304)
    content_text: str | None = Field(default=None, max_length=120_000)
    data_base64: str | None = Field(default=None, max_length=5_600_000)
    url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_kind_payload(self) -> "AttachmentInput":
        if self.kind == "link":
            if self.url is None or self.data_base64 or self.content_text:
                raise ValueError("A link attachment needs one public URL and no inline content.")
            parsed = urlsplit(str(self.url))
            secret_parameters = {"access_token", "apikey", "api_key", "auth", "authorization", "key", "password", "secret", "sig", "signature", "token"}
            if parsed.username or parsed.password or any(name.casefold() in secret_parameters for name, _ in parse_qsl(parsed.query)):
                raise ValueError("Links containing credentials or secret query parameters are not supported.")
        elif self.kind == "image":
            if self.url is not None or not self.data_base64:
                raise ValueError("An image attachment needs encoded image content.")
            if (self.mime_type or "").casefold() not in {
                "image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif",
            }:
                raise ValueError("The image format is not supported.")
        elif self.url is not None or not (self.content_text or self.data_base64):
            raise ValueError("A file attachment needs text or encoded file content.")
        if self.data_base64 and len(self.data_base64) % 4 != 0:
            raise ValueError("Encoded attachment content is malformed.")
        return self


class ResearchRequest(BaseModel):
    """A question submitted for web research."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=12000)
    language: str = Field(default="en", min_length=2, max_length=16)
    response_language: str = Field(default="auto", min_length=2, max_length=16)
    original_question: str | None = Field(default=None, max_length=2000)
    subject: ResearchSubject | None = None
    context: ConversationContext | None = None
    project_id: UUID | None = None
    workflow: WorkflowResearchScope | None = None
    monitor_id: UUID | None = None
    prior_user_questions: tuple[
        Annotated[str, StringConstraints(min_length=1, max_length=500)], ...
    ] = Field(default=(), max_length=4)
    project_context: tuple[
        Annotated[str, StringConstraints(min_length=1, max_length=1500)], ...
    ] = Field(default=(), max_length=8)
    attachments: tuple[AttachmentInput, ...] = Field(default=(), max_length=6)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be empty or whitespace-only")
        return value

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned or any(ch not in "abcdefghijklmnopqrstuvwxyz-" for ch in cleaned):
            raise ValueError("language must be a short language code")
        return cleaned

    @field_validator("response_language")
    @classmethod
    def validate_response_language(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned != "auto" and not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", cleaned):
            raise ValueError("response_language must be a short language code or 'auto'")
        return cleaned

    @model_validator(mode="after")
    def validate_attachment_budget(self) -> "ResearchRequest":
        encoded = sum(len(item.data_base64 or "") for item in self.attachments)
        text = sum(len(item.content_text or "") for item in self.attachments)
        if encoded > 11_200_000 or text > 240_000:
            raise ValueError("Attachments exceed the per-research payload budget.")
        return self


class ModelResponseDebug(BaseModel):
    """Safe, display-only details from the model completion used for research."""

    provider: str = Field(min_length=1)
    model: str = Field(min_length=1)
    finish_reason: str = Field(min_length=1)
    text: str = "Raw model output is omitted from research diagnostics."

    @field_validator("text", mode="before")
    @classmethod
    def omit_raw_output(cls, _: object) -> str:
        # Historical job records may contain responses that echoed prompts.
        return "Raw model output is omitted from research diagnostics."


class SearchDebug(BaseModel):
    """Display-only diagnostics for one search request."""

    query: str = Field(min_length=1)
    status: str = Field(min_length=1)
    result_count: int = Field(ge=0)
    accepted_count: int = Field(ge=0)
    invalid_count: int = Field(ge=0)
    urls: list[str] = Field(default_factory=list, max_length=3)
    error: str | None = None


class FetchDebug(BaseModel):
    """Display-only diagnostics for one webpage retrieval attempt."""

    url: str = Field(min_length=1)
    status: str = Field(min_length=1)
    extracted_characters: int = Field(default=0, ge=0)
    error: str | None = None
    parent_url: str | None = None
    reason: str | None = None


class ResearchTraceEvent(BaseModel):
    """A user-visible event emitted while a research job is running."""

    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    stage: str = Field(min_length=1)
    message: str = Field(min_length=1)
    query: str | None = None
    url: str | None = None


class ResearchProgress(BaseModel):
    """The latest progress snapshot and bounded trace for a running job."""

    stage: str = Field(default="queued", min_length=1)
    message: str = Field(default="Waiting to start research.", min_length=1)
    completed_steps: int = Field(default=0, ge=0)
    total_steps: int | None = Field(default=None, ge=1)
    events: list[ResearchTraceEvent] = Field(default_factory=list, max_length=64)
    diagnostic: ResearchDiagnostic | None = None


class ResearchDebug(BaseModel):
    """Search and retrieval trace retained when a run needs investigation."""

    searches: list[SearchDebug] = Field(default_factory=list, max_length=12)
    fetches: list[FetchDebug] = Field(default_factory=list, max_length=8)
    budget_exhausted: bool = False
    retry_attempts: int = Field(default=0, ge=0)
    synthesis_error_code: str | None = None
    evidence_trace: list["EvidenceStageDebug"] = Field(default_factory=list, max_length=4)


TraceId = Annotated[str, StringConstraints(pattern=r"^(?:p|claim-)\d{1,3}$|^a[12]-\d{1,3}$")]
SourceDigest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]


class EvidenceStageDebug(BaseModel):
    """Bounded identifiers and fixed reason codes; never source text or prompts."""

    stage: Literal["selection", "packet", "synthesis"]
    candidate_count: int = Field(default=0, ge=0)
    pass_index: int | None = Field(default=None, ge=1, le=2)
    items: list["EvidenceTraceItem"] = Field(default_factory=list, max_length=32)
    selected_ids: list[TraceId] = Field(default_factory=list, max_length=32)
    link_count: int = Field(default=0, ge=0)
    links: list["EvidenceTraceLink"] = Field(default_factory=list, max_length=32)
    rejected: list["EvidenceTraceRejection"] = Field(default_factory=list, max_length=32)
    error_code: Literal["provider_failure", "malformed_response", "truncated_response", "synthesis_diagnostic", "legacy_schema", "empty_list_selection", "incomplete_list_selection", "incomplete_facet_selection"] | None = None


class EvidenceTraceItem(BaseModel):
    id: TraceId
    source_digest: SourceDigest | None = None
    source_digests: list[SourceDigest] = Field(default_factory=list, max_length=2)
    facet_ids: list[str] = Field(default_factory=list, max_length=16)
    candidate_facet_ids: list[str] = Field(default_factory=list, max_length=16)


class EvidenceTraceLink(BaseModel):
    from_id: TraceId
    to_id: TraceId


class EvidenceTraceRejection(BaseModel):
    id: TraceId
    reason: Literal["unknown_id", "mixed_schema", "duplicate", "facet_mismatch", "unverified", "invalid_provenance", "packet_excluded", "facet_verification", "not_selected"]


class ResearchResult(BaseModel):
    """The outcome of a research run."""

    model_config = ConfigDict(extra="forbid")

    status: ResearchStatus
    task_name: str | None = Field(default=None, min_length=3, max_length=80)
    answer: str | None = None
    sources: list[Source] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    error: str | None = None
    model_response: ModelResponseDebug | None = None
    research_debug: ResearchDebug | None = None
    evidence: EvidenceReport | None = None
    coverage: list[QuestionFacet] = Field(default_factory=list)
    synthesis: SynthesisRecord | None = None
    completed_at: datetime | None = None
    diagnostic: ResearchDiagnostic | None = None


class ResearchJob(BaseModel):
    """A research request and its current lifecycle state."""

    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    request: ResearchRequest
    parent_job_id: UUID | None = None
    task_name: str | None = Field(default=None, min_length=3, max_length=80)
    archived: bool = False
    status: ResearchStatus = ResearchStatus.QUEUED
    result: ResearchResult | None = None
    error: str | None = None
    progress: ResearchProgress = Field(default_factory=ResearchProgress)
    revision: int = Field(default=0, ge=0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
