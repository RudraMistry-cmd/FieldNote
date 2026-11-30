from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.graph import ClaimRevision, EvidenceEdge


class AnalysisKind(StrEnum):
    COMPARISON = "comparison"
    RISK = "risk"
    HYPOTHESIS = "hypothesis"
    SCENARIO = "scenario"
    TREND = "trend"
    DATASET = "dataset"
    KNOWLEDGE = "knowledge"


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: AnalysisKind
    title: str = Field(min_length=1, max_length=160)
    project_id: UUID | None = None
    claim_ids: list[UUID] = Field(default_factory=list, max_length=200)
    dimensions: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    question: str | None = Field(default=None, max_length=1000)


class PinnedAnalysisClaim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    revision: ClaimRevision
    evidence: tuple[EvidenceEdge, ...] = ()


class AnalysisInputs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    request: AnalysisRequest
    claims: tuple[PinnedAnalysisClaim, ...] = ()


class AnalysisRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    analysis_id: UUID
    operation: str
    parameters: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    input_revision_ids: list[UUID] = Field(default_factory=list)
    input_checksum: str
    calculation_version: str = "1"
    inputs: AnalysisInputs | None = None


class AnalysisResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    kind: AnalysisKind
    title: str
    project_id: UUID | None = None
    status: str = "completed"
    values: dict[str, object] = Field(default_factory=dict)
    citations: list[UUID] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    recipe: AnalysisRecipe
    created_at: datetime
    revision: int = 1


class VisualizationSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chart_type: str
    title: str
    columns: list[str]
    rows: list[list[str | int | float | None]]
    text_alternative: str
    source_claim_ids: list[UUID] = Field(default_factory=list)


class KnowledgeArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    title: str
    artifact_type: str
    content: str
    source_claim_ids: list[UUID] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    revision: int = 1
