"""Typed project workspace contracts."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ProjectTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ProjectText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: ProjectTitle
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    instructions: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)] = ""


class ProjectPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: ProjectTitle | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    archived: bool | None = None


class ProjectInstructions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)]


class Project(BaseModel):
    id: UUID
    title: ProjectTitle
    description: str
    instructions: str
    archived: bool
    deleted: bool
    revision: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime
    conversation_count: int = Field(default=0, ge=0)
    research_run_count: int = Field(default=0, ge=0)
    source_count: int = Field(default=0, ge=0)
    finding_count: int = Field(default=0, ge=0)
    note_count: int = Field(default=0, ge=0)
    memory_count: int = Field(default=0, ge=0)


class ProjectNoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: ShortText = "Note"
    text: ProjectText


class ProjectNote(ProjectNoteCreate):
    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime
    revision: int = Field(ge=0)


class ProjectFindingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: ShortText
    status: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    source_ids: list[str] = Field(default_factory=list, max_length=16)
    excerpts: list[ShortText] = Field(default_factory=list, max_length=16)


class ProjectFinding(ProjectFindingCreate):
    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime
    provenance: str


class ProjectMemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: ProjectText
    kind: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] = "note"
    provenance: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)] = "user-authored"


class ProjectMemory(ProjectMemoryCreate):
    id: UUID
    project_id: UUID
    created_at: datetime
    updated_at: datetime


class ProjectMemoryCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: ProjectText
    updated_at: datetime


class ProjectSource(BaseModel):
    id: UUID
    project_id: UUID
    source_id: str
    url: str
    title: str
    domain: str
    excerpt: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    pinned_at: datetime


class ProjectConversationLink(BaseModel):
    conversation_id: UUID
    project_id: UUID
    provenance: str
    attached_at: datetime
    title: str | None = None


class ProjectResearchLink(BaseModel):
    job_id: UUID
    project_id: UUID
    origin_conversation_id: UUID | None = None
    linked_at: datetime


class ProjectConversion(BaseModel):
    id: UUID
    project_id: UUID
    conversation_id: UUID
    selected: dict[str, Any]
    created_at: datetime


class ProjectDetail(Project):
    conversations: list[ProjectConversationLink] = Field(default_factory=list)
    research_runs: list[ProjectResearchLink] = Field(default_factory=list)
    sources: list[ProjectSource] = Field(default_factory=list)
    findings: list[ProjectFinding] = Field(default_factory=list)
    notes: list[ProjectNote] = Field(default_factory=list)
    memory: list[ProjectMemory] = Field(default_factory=list)
    conversions: list[ProjectConversion] = Field(default_factory=list)


class ProjectAttachConversation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    provenance: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = "user-attached"


class ProjectLinkResearch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: UUID
    origin_conversation_id: UUID | None = None


class ProjectPinSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: UUID
    source_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ProjectConversionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    message_ids: list[UUID] = Field(default_factory=list, max_length=50)
    include_sources: bool = True
    include_findings: bool = True
    include_instructions: bool = False


class ProjectContext(BaseModel):
    """Bounded, untrusted project context passed to the existing research engine."""

    project_id: UUID
    snippets: tuple[str, ...] = Field(default=(), max_length=8)
