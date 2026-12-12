from typing import Literal, Protocol
import base64
import binascii

from pydantic import BaseModel, ConfigDict, Field, field_validator

ModelErrorCode = Literal[
    "configuration", "timeout", "network", "authentication", "rate_limited",
    "not_found", "server", "http_status", "malformed_response", "refused",
    "unsupported_response", "empty_response",
]


class ModelMessage(BaseModel):
    """A text message with optional validated image inputs."""

    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    role: Literal["system", "user", "assistant"]
    content: str
    image_data_urls: tuple[str, ...] = ()

    @field_validator("image_data_urls")
    @classmethod
    def validate_image_data_urls(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if len(values) > 6:
            raise ValueError("At most six images may be included in a model message.")
        allowed = {"image/png", "image/jpeg", "image/webp", "image/gif"}
        for value in values:
            if not value.startswith("data:") or ";base64," not in value:
                raise ValueError("Images must use a base64 data URL.")
            header, payload = value.split(";base64,", 1)
            if header[5:].casefold() not in allowed:
                raise ValueError("The image format is not supported.")
            try:
                decoded = base64.b64decode(payload, validate=True)
            except (binascii.Error, ValueError):
                raise ValueError("The image payload is malformed.") from None
            if not decoded or len(decoded) > 4 * 1024 * 1024:
                raise ValueError("Each image must be between 1 byte and 4 MB.")
        return values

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
