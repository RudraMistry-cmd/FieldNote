from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ContextItem(BaseModel):
    id: str
    kind: str
    text: str
    provenance: str
    recorded_at: datetime | None = None
    status: str | None = None
    run_id: str | None = None
    source_urls: list[str] = Field(default_factory=list)


class ConversationContext(BaseModel):
    recent: list[ContextItem] = Field(default_factory=list)
    project: list[ContextItem] = Field(default_factory=list)
    evidence: list[ContextItem] = Field(default_factory=list)
    summary: ContextItem | None = None


class SummaryRevision(BaseModel):
    revision: int
    items: list[ContextItem]
    created_at: datetime
    mode: Literal["generated", "corrected", "deleted"]


class SummaryCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    revision: int = Field(ge=1)
    text: str = Field(min_length=1, max_length=1200)


class ContextPreview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=2000)
    use_memory: bool = True
