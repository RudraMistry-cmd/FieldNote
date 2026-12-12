from typing import Literal
import base64

import httpx2
from pydantic import BaseModel, Field, HttpUrl, SecretStr, ValidationError

from app.llm.base import ModelProviderError, ModelRequest, ModelResponse, ModelUsage


class _AssistantMessage(BaseModel):
    role: Literal["assistant"]
    content: str | None = None
    refusal: str | None = None


class _Choice(BaseModel):
    message: _AssistantMessage
    # Ollama can return a completed assistant message with a JSON ``null``
    # finish reason.  Keep the field required (so malformed responses still
    # fail validation), but accept that provider-specific value here and
    # normalize it to the provider-independent ``stop`` reason below.
    finish_reason: Literal["stop", "length", "tool_calls", "function_call", "content_filter"] | None


class _Usage(BaseModel):
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)


class _Completion(BaseModel):
    model: str = Field(min_length=1)
    choices: list[_Choice] = Field(min_length=1, max_length=1)
    usage: _Usage | None = None


def _decode_image_url(value: str) -> tuple[str, str] | None:
    if not value.startswith("data:") or ";base64," not in value:
        return None
    header, payload = value.split(";base64,", 1)
    mime = header[5:]
    return (mime, payload) if mime.startswith("image/") and payload else None


def _openai_message_payload(message: ModelMessage) -> dict[str, object]:
    if not message.image_data_urls:
        return {"role": message.role, "content": message.content}
    parts: list[dict[str, object]] = [{"type": "text", "text": message.content}]
    for data_url in message.image_data_urls:
        if _decode_image_url(data_url) is None:
            raise ModelProviderError("configuration", "The attached image format is invalid.")
        parts.append({"type": "image_url", "image_url": {"url": data_url}})
    return {"role": message.role, "content": parts}


class ChatCompletionProvider:
    """Use a configured Chat Completions endpoint for text and validated images."""

    def __init__(
        self,
        *,
        provider: str,
        endpoint: HttpUrl,
        model: str,
        timeout: float,
        limit_field: Literal["max_tokens", "max_completion_tokens"],
        api_key: SecretStr | None = None,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._provider = provider
        self._url = f"{str(endpoint).rstrip('/')}/chat/completions"
        self._model = model
        self._timeout = timeout
        self._limit_field = limit_field
        self._api_key = api_key
        self._transport = transport

    def generate(self, request: ModelRequest) -> ModelResponse:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [_openai_message_payload(message) for message in request.messages],
            "stream": False,
            self._limit_field: request.max_output_tokens,
        }
        if request.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}
            if self._provider == "ollama":
                # Keep the structured output allowance available for visible JSON.
                payload["reasoning_effort"] = "none"
                payload["temperature"] = 0
        headers = {}
        if self._api_key is not None:
            headers["Authorization"] = f"Bearer {self._api_key.get_secret_value()}"

        try:
            with httpx2.Client(
                timeout=min(self._timeout, request.timeout_seconds or self._timeout), transport=self._transport,
                follow_redirects=False, trust_env=False,
            ) as client:
                response = client.post(self._url, json=payload, headers=headers)
        except httpx2.TimeoutException:
            raise ModelProviderError("timeout", "The model endpoint timed out.") from None
        except httpx2.RequestError:
            raise ModelProviderError("network", "Could not communicate with the model endpoint.") from None

        _check_status(response.status_code)
        try:
            completion = _Completion.model_validate_json(response.content, strict=True)
        except ValidationError:
            raise ModelProviderError(
                "malformed_response", "The model endpoint returned an invalid completion."
            ) from None
        return self._normalize(completion)

    def _normalize(self, completion: _Completion) -> ModelResponse:
        choice = completion.choices[0]
        if choice.finish_reason == "content_filter" or choice.message.refusal:
            raise ModelProviderError("refused", "The model declined to return text for this request.")
        if choice.finish_reason not in (None, "stop", "length"):
            raise ModelProviderError(
                "unsupported_response", "The model returned a tool call instead of a text completion."
            )
        text = choice.message.content
        if not text or not text.strip():
            message = (
                "The model reached its output limit before returning text."
                if choice.finish_reason == "length" else "The model returned empty text."
            )
            raise ModelProviderError("empty_response", message)
        usage = completion.usage
        return ModelResponse(
            text=text,
            provider=self._provider,
            model=completion.model,
            # Some local OpenAI-compatible servers (notably Ollama) leave
            # finish_reason null for a normal text completion.  Once content
            # has been validated, that is equivalent to a normal stop.
            finish_reason=choice.finish_reason or "stop",
            usage=ModelUsage(
                input_tokens=usage.prompt_tokens, output_tokens=usage.completion_tokens,
            ) if usage is not None else None,
        )


class AnthropicProvider:
    """Use Anthropic's native Messages API."""

    def __init__(self, *, endpoint: HttpUrl, model: str, timeout: float, api_key: SecretStr, transport=None) -> None:
        self._url = f"{str(endpoint).rstrip('/')}/messages"
        self._model, self._timeout, self._api_key, self._transport = model, timeout, api_key, transport

    def generate(self, request: ModelRequest) -> ModelResponse:
        system = "\n\n".join(message.content for message in request.messages if message.role == "system")
        messages = [{
            "role": message.role,
            "content": ([{"type": "text", "text": message.content}, *[
                {"type": "image", "source": {"type": "base64", "media_type": mime,
                                                "data": payload}}
                for data_url in message.image_data_urls
                for parsed in [_decode_image_url(data_url)] if parsed
                for mime, payload in [parsed]
            ]] if message.image_data_urls else message.content),
        } for message in request.messages if message.role != "system"]
        payload = {"model": self._model, "max_tokens": request.max_output_tokens, "messages": messages}
        if system:
            payload["system"] = system
        try:
            with httpx2.Client(timeout=min(self._timeout, request.timeout_seconds or self._timeout), transport=self._transport, follow_redirects=False, trust_env=False) as client:
                response = client.post(self._url, json=payload, headers={"x-api-key": self._api_key.get_secret_value(), "anthropic-version": "2023-06-01"})
        except httpx2.TimeoutException:
            raise ModelProviderError("timeout", "The model endpoint timed out.") from None
        except httpx2.RequestError:
            raise ModelProviderError("network", "Could not communicate with the model endpoint.") from None
        _check_status(response.status_code)
        try:
            data = response.json()
            text = "".join(item.get("text", "") for item in data.get("content", []) if item.get("type") == "text")
            if not text.strip():
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise ModelProviderError("malformed_response", "The model endpoint returned an invalid completion.") from None
        return ModelResponse(text=text, provider="anthropic", model=str(data.get("model", self._model)), finish_reason="length" if data.get("stop_reason") == "max_tokens" else "stop")


class GoogleProvider:
    """Use Google's Generative Language API."""

    def __init__(self, *, endpoint: HttpUrl, model: str, timeout: float, api_key: SecretStr, transport=None) -> None:
        self._url = f"{str(endpoint).rstrip('/')}/v1beta/models/{model}:generateContent"
        self._model, self._timeout, self._api_key, self._transport = model, timeout, api_key, transport

    def generate(self, request: ModelRequest) -> ModelResponse:
        system = "\n\n".join(message.content for message in request.messages if message.role == "system")
        contents = [{
            "role": "user" if message.role == "user" else "model",
            "parts": ([{"text": message.content}, *[
                {"inlineData": {"mimeType": mime, "data": payload}}
                for data_url in message.image_data_urls
                for parsed in [_decode_image_url(data_url)] if parsed
                for mime, payload in [parsed]
            ]] if message.image_data_urls else [{"text": message.content}]),
        } for message in request.messages if message.role != "system"]
        payload = {"contents": contents, "generationConfig": {"maxOutputTokens": request.max_output_tokens}}
        if request.response_format == "json_object":
            payload["generationConfig"]["responseMimeType"] = "application/json"
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        try:
            with httpx2.Client(timeout=min(self._timeout, request.timeout_seconds or self._timeout), transport=self._transport, follow_redirects=False, trust_env=False) as client:
                response = client.post(self._url, params={"key": self._api_key.get_secret_value()}, json=payload)
        except httpx2.TimeoutException:
            raise ModelProviderError("timeout", "The model endpoint timed out.") from None
        except httpx2.RequestError:
            raise ModelProviderError("network", "Could not communicate with the model endpoint.") from None
        _check_status(response.status_code)
        try:
            data = response.json()
            text = "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])
            if not text.strip():
                raise ValueError
        except (KeyError, IndexError, TypeError, ValueError):
            raise ModelProviderError("malformed_response", "The model endpoint returned an invalid completion.") from None
        finish = data["candidates"][0].get("finishReason")
        return ModelResponse(text=text, provider="google", model=self._model, finish_reason="length" if finish == "MAX_TOKENS" else "stop")


def _check_status(status: int) -> None:
    if 200 <= status < 300:
        return
    if status in (401, 403):
        raise ModelProviderError("authentication", "The model endpoint denied access.", status)
    if status == 404:
        raise ModelProviderError("not_found", "The model or endpoint was not found. Check the model name and base URL.", status)
    if status == 408:
        raise ModelProviderError("timeout", "The model endpoint timed out.", status)
    if status == 429:
        raise ModelProviderError("rate_limited", "The model endpoint rate-limited the request.", status)
    if status >= 500:
        raise ModelProviderError("server", "The model endpoint is temporarily unavailable.", status)
    if 300 <= status < 400:
        raise ModelProviderError("http_status", "The model endpoint returned an unexpected redirect.", status)
    raise ModelProviderError("http_status", f"The model endpoint rejected the request (HTTP {status}).", status)
