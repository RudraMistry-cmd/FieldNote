from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator


class MonitorInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=120)
    kind: Literal["source", "topic", "project", "regulatory", "organization"]
    target: str = Field(min_length=3, max_length=400)
    cadence: Literal["daily", "weekly"]
    timezone: str = Field(default="UTC", max_length=80)
    project_id: UUID | None = None
    opted_in: Literal[True]
    minimum_changes: int = Field(default=1, ge=1, le=10)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose an available IANA timezone.") from None
        return value

    @model_validator(mode="after")
    def validate_scope(self):
        if self.kind == "source":
            url = HttpUrl(self.target)
            if url.username or url.password or url.query or url.fragment or url.port not in (80, 443):
                raise ValueError("Use a public source URL without credentials, query, or fragment.")
        elif self.kind == "project" and self.project_id is None:
            raise ValueError("A project monitor requires a project.")
        return self


class Monitor(MonitorInput):
    id: UUID
    next_at: datetime
    created_at: datetime
    paused: bool = False


class Observation(BaseModel):
    url: HttpUrl
    excerpt: str
    locator: str | None = None


class MonitorCheck(BaseModel):
    id: UUID
    monitor_id: UUID
    due_at: datetime
    finished_at: datetime | None = None
    status: Literal["queued", "running", "baseline", "unchanged", "changed", "partial", "failed"] = "queued"
    job_id: UUID | None = None
    digest: str | None = None
    observations: list[Observation] = Field(default_factory=list)
    added: list[Observation] = Field(default_factory=list)
    removed: list[Observation] = Field(default_factory=list)
    limitation: str | None = None
    read: bool = False
    missed: int = Field(default=0, ge=0)
