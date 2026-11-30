from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

ModelErrorCode = Literal[
    "configuration", "timeout", "network", "authentication", "rate_limited",
    "not_found", "server", "http_status", "malformed_response", "refused",
    "unsupported_response", "empty_response",
]


class ModelMessage(BaseModel):
    """A text message in a model conversation."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    role: Literal["system", "user", "assistant"]
    content: str

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Model messages must contain text.")
        return value


class ModelRequest(BaseModel):
    """A provider-independent request for one text completion."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    messages: tuple[ModelMessage, ...] = Field(min_length=1)
    max_output_tokens: int = Field(default=1024, strict=True, gt=0)
    response_format: Literal["text", "json_object"] = "text"
    timeout_seconds: float | None = Field(default=None, gt=0)


class ModelUsage(BaseModel):
    """Token counts reported by the endpoint, when available."""

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class ModelResponse(BaseModel):
    """A text completion with its model identity and termination reason."""

    text: str
    provider: str
    model: str
    finish_reason: Literal["stop", "length"]
    usage: ModelUsage | None = None


class ModelProviderError(RuntimeError):
    """A sanitized failure with a machine-readable category."""

    def __init__(self, code: ModelErrorCode, message: str, status_code: int | None = None) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class ModelProvider(Protocol):
    """The only model operation required by the research engine."""

    def generate(self, request: ModelRequest) -> ModelResponse:
        """Generate one response or raise ModelProviderError."""
        ...
