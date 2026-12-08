from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.source import SourceReference


class EvidenceStatus(str, Enum):
    """What the retrieved evidence supports about a claim."""

    VERIFIED = "verified"
    CORROBORATED = "corroborated"
    INFERRED = "inferred"
    WEAKLY_SUPPORTED = "weakly_supported"
    CONFLICTING = "conflicting"
    UNKNOWN = "unknown"


class SourceEvidence(BaseModel):
    """Relevance and provenance assessment for one retrieved source."""

    model_config = ConfigDict(extra="forbid")

    source: SourceReference
    relevance: str = Field(min_length=1)
    provenance: str = Field(min_length=1)
    independence_group: str = Field(min_length=1)
    notes: str = Field(min_length=1)


class EvidenceAssessment(BaseModel):
    """A claim with only the source-backed support that was verified."""

    model_config = ConfigDict(extra="forbid")

    claim: str = Field(min_length=1)
    status: EvidenceStatus
    sources: list[SourceReference] = Field(default_factory=list)
    excerpts: list[str] = Field(default_factory=list)
    direct_support: bool
    independent_source_count: int = Field(ge=0)
    rationale: str = Field(min_length=1)


class EvidenceReport(BaseModel):
    """Evidence assessments exposed to answer synthesis and the API."""

    model_config = ConfigDict(extra="forbid")

    source_assessments: list[SourceEvidence] = Field(default_factory=list)
    assessments: list[EvidenceAssessment] = Field(default_factory=list)
    unresolved: list[str] = Field(default_factory=list)
    provider_error_code: str | None = None


class QuestionFacet(BaseModel):
    id: str = ""
    label: str
    criterion: str
    subject: str | None = None
    other_subject: str | None = None
    source_hint: str | None = None
    section: str | None = None
    version: str | None = None
    item_count: int | None = None
    requires_pdf: bool = False
    requires_page: bool = False
    status: Literal["supported", "conflicting", "unanswered"] = "unanswered"
    support_basis: Literal["direct", "inferred"] | None = None
    citation_numbers: list[int] = Field(default_factory=list)
