from datetime import UTC, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ClaimStatus(str, Enum):
    VERIFIED = "verified"
    CORROBORATED = "corroborated"
    WEAKLY_SUPPORTED = "weakly_supported"
    CONFLICTING = "conflicting"
    UNKNOWN = "unknown"
    UNRESOLVED = "unresolved"


class EvidenceRelation(str, Enum):
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    text: str = Field(min_length=1)
    status: ClaimStatus
    confidence: float = Field(ge=0, le=1)
    recorded_at: datetime
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    provenance: str = Field(min_length=1)
    origin_job_id: UUID | None = None
    origin_conversation_id: UUID | None = None
    revision: int = Field(ge=1)
    visibility: str = "project"


class ClaimRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    claim_id: UUID
    revision: int = Field(ge=1)
    text: str = Field(min_length=1)
    status: ClaimStatus
    confidence: float = Field(ge=0, le=1)
    recorded_at: datetime
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    provenance: str = Field(min_length=1)
    created_at: datetime


class EvidenceEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    claim_id: UUID
    source_id: str = Field(min_length=1)
    source_url: HttpUrl
    excerpt: str = Field(min_length=1)
    locator: str | None = None
    relation: EvidenceRelation = EvidenceRelation.SUPPORTS
    dependency_group: str | None = None
    origin_job_id: UUID | None = None
    origin_conversation_id: UUID | None = None
    retrieved_at: datetime | None = None
    project_id: UUID | None = None
    workflow_id: UUID | None = None
    workflow_task_id: UUID | None = None
    worker_role: str | None = None


class SourceLineage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str
    source_url: HttpUrl
    dependency_group: str
    dependency_kind: str = "independent"
    parent_source_id: str | None = None
    parent_url: HttpUrl | None = None


class Contradiction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    claim_a: UUID
    claim_b: UUID
    explanation: str
    status: str = "unresolved"
    created_at: datetime


class CoverageRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    question: str
    expected_topics: list[str] = Field(default_factory=list)
    covered_topics: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    created_at: datetime


class VerificationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    claim_id: UUID
    check_type: str
    passed: bool
    details: str
    checked_at: datetime


class Entity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    name: str
    entity_type: str
    confidence: float = Field(ge=0, le=1)
    status: str = "proposed"


class EntityAlias(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    entity_id: UUID
    alias: str
    confidence: float = Field(ge=0, le=1)
    status: str = "ambiguous"


class RelationshipAssertion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    project_id: UUID | None = None
    subject_id: UUID
    predicate: str
    object_id: UUID
    evidence_edge_ids: list[UUID] = Field(default_factory=list)
    status: str = "proposed"
    confidence: float = Field(ge=0, le=1)


class EvidenceAudit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    citation_count: int = 0
    valid_citation_count: int = 0
    unsupported_claims: list[str] = Field(default_factory=list)
    unresolved_gaps: list[str] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)


class CreateEntity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    entity_type: str = Field(min_length=1)
    project_id: UUID | None = None


class CreateRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject_id: UUID
    predicate: str = Field(min_length=1)
    object_id: UUID
    evidence_edge_ids: list[UUID] = Field(min_length=1)
    project_id: UUID | None = None
