from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.findings import Finding
from app.models.source import Source


class ResearchStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"


class ResearchRequest(BaseModel):
    """A question submitted for web research."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1)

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
    text: str = Field(min_length=1, max_length=20_000)


class ResearchResult(BaseModel):
    """The outcome of a research run."""

    model_config = ConfigDict(extra="forbid")

    status: ResearchStatus
    answer: str | None = None
    sources: list[Source] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    error: str | None = None
    model_response: ModelResponseDebug | None = None
    completed_at: datetime | None = None


class ResearchJob(BaseModel):
    """A research request and its current lifecycle state."""

    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    request: ResearchRequest
    status: ResearchStatus = ResearchStatus.QUEUED
    result: ResearchResult | None = None
    error: str | None = None
