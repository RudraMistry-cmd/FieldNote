from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.source import SourceReference


class Finding(BaseModel):
    """Information collected from one or more sources."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    sources: list[SourceReference] = Field(min_length=1)
    excerpt: str | None = None
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Optional model-reported confidence from 0.0 to 1.0. "
            "This value is not verified truth."
        ),
    )

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("finding text must not be empty or whitespace-only")
        return value
