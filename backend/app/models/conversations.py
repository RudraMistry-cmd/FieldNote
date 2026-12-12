from datetime import datetime
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.models.research import AttachmentInput, ResearchDiagnostic, ResearchStatus
from app.models.context import ConversationContext
from app.models.source import SourceReference
from app.subjects import ResearchSubject

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class ConversationTitle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title


class CreateConversation(ConversationTitle):
    title: Title = "New conversation"


class SendMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: MessageText
    language: str = Field(default="en", min_length=2, max_length=16, pattern=r"^[A-Za-z-]+$")
    response_language: str = Field(default="auto", min_length=2, max_length=16,
                                  pattern=r"^(?:auto|[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*)$")
    reuse_verified: bool = False
    use_memory: bool = True
    project_id: UUID | None = None
    attachments: tuple[AttachmentInput, ...] = Field(default=(), max_length=6)

    @model_validator(mode="after")
    def validate_attachment_budget(self) -> "SendMessage":
        if sum(len(item.data_base64 or "") for item in self.attachments) > 11_200_000:
            raise ValueError("Attachments exceed the per-message payload budget.")
        if sum(len(item.content_text or "") for item in self.attachments) > 240_000:
            raise ValueError("Attachments exceed the per-message text budget.")
        return self


class AttachmentReference(BaseModel):
    kind: str
    name: str
    mime_type: str | None = None
    size_bytes: int | None = None
    url: str | None = None


class Conversation(BaseModel):
    id: UUID
    title: Title
    created_at: datetime
    updated_at: datetime
    archived: bool
    deleted: bool
    revision: int
    project_id: UUID | None = None


class ConversationMessage(BaseModel):
    id: UUID
    role: MessageRole
    text: str | None
    created_at: datetime
    revision: int
    reply_to: UUID | None
    research_run_id: UUID | None
    status: ResearchStatus
    progress: str | None = None
    diagnostic: ResearchDiagnostic | None = None
    sources: list[SourceReference] = Field(default_factory=list)
    reused: bool = False
    context_used: ConversationContext | None = None
    attachments: list[AttachmentReference] = Field(default_factory=list)


class ConversationDetail(Conversation):
    messages: list[ConversationMessage]
    active_subjects: list[ResearchSubject] = Field(default_factory=list)
