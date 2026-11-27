from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SourceReference(BaseModel):
    """A pointer to a source cited by a finding."""

    model_config = ConfigDict(extra="forbid")

    url: HttpUrl
    source_id: str | None = None


class SourcePage(BaseModel):
    page_number: int = Field(ge=1)
    text: str = Field(min_length=1)


class DiscoveredLink(BaseModel):
    url: HttpUrl
    title: str = Field(min_length=1)


class Source(SourceReference):
    """A web source discovered or retrieved during research."""

    title: str = Field(min_length=1)
    snippet: str | None = None
    extracted_text: str | None = None
    content_type: str | None = None
    retrieved_at: datetime | None = None
    canonical_url: HttpUrl | None = None
    pages: list[SourcePage] = Field(default_factory=list)
    discovered_links: list[DiscoveredLink] = Field(default_factory=list, max_length=32)
