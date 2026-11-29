from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.evidence import EvidenceAssessment
from app.models.graph import EvidenceEdge
from app.models.research import ResearchDiagnostic


class WorkflowType(StrEnum):
    COMPETITIVE = "competitive_intelligence"
    TECHNICAL = "technical_teardown"
    PRODUCT = "product_comparison"
    REGULATORY = "regulatory_policy_brief"
    HISTORICAL = "historical_reconstruction"
    INVESTIGATIVE = "investigative_analysis"


class WorkflowStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    PARTIAL = "partial"
    CANCELLED = "cancelled"
    FAILED = "failed"


class TaskStatus(StrEnum):
    QUEUED = "queued"
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    workflow_type: WorkflowType
    name: str
    description: str
    expected_source_types: list[str] = Field(default_factory=list)
    evidence_criteria: list[str] = Field(default_factory=list)
    stopping_criteria: list[str] = Field(default_factory=list)
    version: int = 1


class WorkflowPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_tasks: int = Field(default=8, ge=1, le=32)
    max_workers: int = Field(default=3, ge=1, le=8)
    allow_delegation: bool = False
    budget_units: int = Field(default=8, ge=1, le=100)
    jurisdiction: str | None = None
    source_types: list[str] = Field(default_factory=list)


class WorkflowObjective(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000)
    scope: str = Field(min_length=1, max_length=2000)
    expected_outputs: list[str] = Field(default_factory=list)


class WorkflowTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    workflow_id: UUID
    name: str
    role: str
    status: TaskStatus = TaskStatus.PENDING
    dependencies: list[UUID] = Field(default_factory=list)
    reason: str
    budget_units: int = Field(default=1, ge=1)
    observation: str | None = None
    research_job_id: UUID | None = None
    objective: str | None = None
    source_scope: list[str] = Field(default_factory=list)
    project_id: UUID | None = None
    revision: int = 1
    progress: str | None = None
    diagnostic: ResearchDiagnostic | None = None
    recovered: bool = False
    source_count: int = 0


class TaskAttempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    task_id: UUID
    attempt: int = Field(ge=1)
    status: TaskStatus
    diagnostic: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class WorkflowRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    template: WorkflowTemplate
    objective: WorkflowObjective
    policy: WorkflowPolicy
    status: WorkflowStatus = WorkflowStatus.QUEUED
    delegated: bool = False
    delegation_reason: str | None = None
    stop_reason: str | None = None
    budget_used: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    revision: int = 1


class WorkflowOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    workflow_id: UUID
    status: WorkflowStatus
    report: str
    claim_ids: list[UUID] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    research_job_ids: list[UUID] = Field(default_factory=list)
    evidence_count: int = 0
    completed_tasks: list[UUID] = Field(default_factory=list)
    partial_tasks: list[UUID] = Field(default_factory=list)
    failed_tasks: list[UUID] = Field(default_factory=list)
    unresolved_gaps: list[str] = Field(default_factory=list)
    cancelled_tasks: list[UUID] = Field(default_factory=list)
    passages: list[EvidenceEdge] = Field(default_factory=list)
    contradictions: list[EvidenceAssessment] = Field(default_factory=list)
    stop_reason: str | None = None
    budget_used: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CreateWorkflow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_type: WorkflowType
    objective: WorkflowObjective
    project_id: UUID | None = None
    policy: WorkflowPolicy = Field(default_factory=WorkflowPolicy)
