from datetime import UTC, datetime
from enum import Enum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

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


class ResearchRequest(BaseModel):
    """A question submitted for web research."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=12000)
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

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be empty or whitespace-only")
        return value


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
