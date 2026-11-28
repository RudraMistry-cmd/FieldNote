import json

import httpx2
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.llm import (
    ModelMessage,
    ModelProviderError,
    ModelRequest,
    get_configured_model_provider,
)


@pytest.fixture
def request_data() -> ModelRequest:
    return ModelRequest(
        messages=(
            ModelMessage(role="system", content="Give a concise answer."),
            ModelMessage(role="user", content="Define a corpus."),
        ),
        max_output_tokens=32,
    )


def _completion(
    content: str | None = "A collection of texts.",
    finish_reason: str = "stop",
    refusal: str | None = None,
) -> dict:
    return {
        "model": "served-model",
        "choices": [{
            "message": {"role": "assistant", "content": content, "refusal": refusal},
            "finish_reason": finish_reason,
        }],
        "usage": {"prompt_tokens": 18, "completion_tokens": 6, "total_tokens": 24},
    }


def test_ollama_uses_default_base_and_local_token_limit_without_cloud_credentials(request_data):
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.method == "POST"
        assert str(request.url) == "http://127.0.0.1:11434/v1/chat/completions"
        assert "Authorization" not in request.headers
        assert request.extensions["timeout"]["read"] == 17
        assert json.loads(request.content) == {
            "model": "local:test",
            "messages": [
                {"role": "system", "content": "Give a concise answer."},
                {"role": "user", "content": "Define a corpus."},
            ],
            "stream": False,
            "max_tokens": 32,
        }
        return httpx2.Response(200, json=_completion())

    provider = get_configured_model_provider(
        Settings(
            _env_file=None, model_provider="ollama", model_name="local:test",
            model_timeout_seconds=17, cloud_model_api_key="unused-test-key",
        ),
        transport=httpx2.MockTransport(handler),
    )
    result = provider.generate(request_data)
    assert result.text == "A collection of texts."
    assert result.model == "served-model"
    assert result.provider == "ollama"
    assert result.finish_reason == "stop"
    assert result.usage.model_dump() == {"input_tokens": 18, "output_tokens": 6}


def test_cloud_provider_uses_configured_https_base_and_key_and_reports_truncation(request_data):
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == "https://example.org/gateway/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer cloud-test-key"
        payload = json.loads(request.content)
        assert payload["model"] == "cloud:test"
        assert payload["max_completion_tokens"] == 32
        assert payload["response_format"] == {"type": "json_object"}
        assert "reasoning_effort" not in payload
        assert "max_tokens" not in payload
        assert payload["stream"] is False
        completion = _completion("Partial text", "length")
        del completion["usage"]
        return httpx2.Response(200, json=completion)

    settings = Settings(
        _env_file=None, model_provider="openai-compatible", model_name="cloud:test",
        cloud_model_endpoint="https://example.org/gateway/v1/", cloud_model_api_key="cloud-test-key",
    )
    provider = get_configured_model_provider(settings, transport=httpx2.MockTransport(handler))
    result = provider.generate(request_data.model_copy(update={"response_format": "json_object"}))
    assert result.text == "Partial text"
    assert result.finish_reason == "length"
    assert result.provider == "openai-compatible"
    assert result.usage is None
    assert "cloud-test-key" not in repr(settings)
    assert "cloud-test-key" not in repr(provider)


def test_ollama_json_generation_requests_reasoning_off(request_data):
    def handler(request: httpx2.Request) -> httpx2.Response:
        payload = json.loads(request.content)
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["reasoning_effort"] == "none"
        assert payload["temperature"] == 0
        return httpx2.Response(200, json=_completion('{"tasks": []}'))

    provider = get_configured_model_provider(
        Settings(_env_file=None, model_provider="ollama", model_name="local:test"),
        transport=httpx2.MockTransport(handler),
    )
    response = provider.generate(request_data.model_copy(update={"response_format": "json_object"}))
    assert response.text == '{"tasks": []}'


def test_google_json_generation_accepts_gemini_json_text(request_data):
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.url.params["key"] == "google-test-key"
        payload = json.loads(request.content)
        assert payload["generationConfig"]["responseMimeType"] == "application/json"
        assert payload["contents"][0]["role"] == "user"
        return httpx2.Response(200, json={
            "candidates": [{
                "content": {"parts": [{"text": "```json\n" + json.dumps({"answer": "ok"}) + "\n```"}]},
                "finishReason": "STOP",
            }],
            "modelVersion": "gemini-test",
        })

    provider = get_configured_model_provider(
        Settings(
            _env_file=None, model_provider="google", model_name="gemini-test",
            cloud_model_api_key="google-test-key", model_timeout_seconds=17,
        ),
        transport=httpx2.MockTransport(handler),
    )
    response = provider.generate(request_data.model_copy(update={"response_format": "json_object"}))
    assert response.provider == "google"
    assert response.finish_reason == "stop"
    assert response.text.startswith("```json")


def test_ollama_accepts_null_finish_reason_for_valid_text(request_data):
    def handler(_request: httpx2.Request) -> httpx2.Response:
        completion = _completion('{"tasks": []}')
        completion["choices"][0]["finish_reason"] = None
        return httpx2.Response(200, json=completion)

    provider = get_configured_model_provider(
        Settings(_env_file=None, model_provider="ollama", model_name="local:test"),
        transport=httpx2.MockTransport(handler),
    )
    response = provider.generate(request_data.model_copy(update={"response_format": "json_object"}))
    assert response.text == '{"tasks": []}'
    assert response.finish_reason == "stop"


@pytest.mark.parametrize(
    "options, expected_setting",
    [
        ({}, "WRA_MODEL_PROVIDER"),
        ({"model_provider": "ollama", "model_name": " "}, "WRA_MODEL_NAME"),
        ({"model_provider": "openai-compatible", "model_name": "x"}, "WRA_CLOUD_MODEL_ENDPOINT"),
        ({"model_provider": "openai-compatible", "model_name": "x",
          "cloud_model_endpoint": "http://example.org/v1", "cloud_model_api_key": "test-key"},
         "WRA_CLOUD_MODEL_ENDPOINT"),
        ({"model_provider": "openai-compatible", "model_name": "x",
          "cloud_model_endpoint": "https://example.org/v1"}, "WRA_CLOUD_MODEL_API_KEY"),
        ({"model_provider": "openai-compatible", "model_name": "x",
          "cloud_model_endpoint": "https://example.org/v1", "cloud_model_api_key": "bad\nkey"},
         "WRA_CLOUD_MODEL_API_KEY"),
    ],
)
def test_missing_or_unsafe_configuration_fails_without_an_http_request(options, expected_setting):
    def handler(_request: httpx2.Request) -> httpx2.Response:
        pytest.fail("Invalid model configuration must never contact the endpoint")

    with pytest.raises(ModelProviderError, match=expected_setting) as error:
        get_configured_model_provider(
            Settings(_env_file=None, **options), transport=httpx2.MockTransport(handler),
        )
    assert error.value.code == "configuration"


def test_model_configuration_loads_from_env_file(tmp_path, request_data):
    env = tmp_path / ".env"
    env.write_text(
        "WRA_MODEL_PROVIDER=ollama\n"
        "WRA_MODEL_NAME=local:test\n"
        "WRA_MODEL_TIMEOUT_SECONDS=11\n"
        "WRA_LOCAL_MODEL_ENDPOINT=http://127.0.0.1:11435/v1/\n",
        encoding="utf-8",
    )

    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.url.port == 11435
        assert request.url.path == "/v1/chat/completions"
        assert json.loads(request.content)["model"] == "local:test"
        return httpx2.Response(200, json=_completion())

    settings = Settings(_env_file=env)
    assert settings.model_timeout_seconds == 11
    provider = get_configured_model_provider(settings, transport=httpx2.MockTransport(handler))
    assert provider.generate(request_data).provider == "ollama"


def test_invalid_environment_is_a_sanitized_provider_configuration_error(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.model_preferences.MODEL_PREFERENCES_FILE", tmp_path / "preferences.json")
    monkeypatch.setenv("WRA_MODEL_PROVIDER", "private-invalid-selector")
    with pytest.raises(ModelProviderError) as error:
        get_configured_model_provider()
    assert error.value.code == "configuration"
    assert "private-invalid-selector" not in str(error.value)


@pytest.mark.parametrize("endpoint", [
    "https://user:hidden-value@example.org/v1",
    "https://example.org/v1?token=hidden-value",
    "https://example.org/v1#hidden-value",
    "https://example.org/v1/chat/completions/",
])
def test_endpoint_validation_redacts_invalid_values(endpoint):
    with pytest.raises(ValidationError, match="cloud_model_endpoint") as error:
        Settings(_env_file=None, cloud_model_endpoint=endpoint)
    assert "hidden-value" not in str(error.value)


@pytest.mark.parametrize("status, code", [
    (307, "http_status"), (400, "http_status"), (401, "authentication"), (403, "authentication"),
    (404, "not_found"), (408, "timeout"), (429, "rate_limited"), (503, "server"),
])
def test_http_failures_do_not_expose_body_redirect_or_retry(status, code, request_data):
    calls = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        assert request.headers["Authorization"] == "Bearer cloud-test-key"
        return httpx2.Response(
            status, text="Sensitive provider output cloud-test-key",
            headers={"Location": "https://other.example/"},
        )

    provider = get_configured_model_provider(
        Settings(
            _env_file=None, model_provider="openai-compatible", model_name="cloud:test",
            cloud_model_endpoint="https://example.org/v1", cloud_model_api_key="cloud-test-key",
        ),
        transport=httpx2.MockTransport(handler),
    )
    with pytest.raises(ModelProviderError) as error:
        provider.generate(request_data)
    assert len(calls) == 1
    assert (error.value.code, error.value.status_code) == (code, status)
    assert "cloud-test-key" not in str(error.value)


@pytest.mark.parametrize("exception, code", [
    (httpx2.ReadTimeout, "timeout"), (httpx2.ConnectError, "network"),
])
def test_network_errors_are_sanitized(exception, code, request_data):
    def handler(_request: httpx2.Request) -> httpx2.Response:
        raise exception("Sensitive upstream details")

    provider = get_configured_model_provider(
        Settings(_env_file=None, model_provider="ollama", model_name="local:test"),
        transport=httpx2.MockTransport(handler),
    )
    with pytest.raises(ModelProviderError) as error:
        provider.generate(request_data)
    assert error.value.code == code
    assert "Sensitive upstream details" not in str(error.value)


@pytest.mark.parametrize("body, code", [
    ("not JSON", "malformed_response"),
    ({"choices": []}, "malformed_response"),
    (_completion(finish_reason="unknown"), "malformed_response"),
    (_completion(None, "stop", "Sensitive refusal text"), "refused"),
    (_completion(None, "content_filter"), "refused"),
    (_completion(None, "tool_calls"), "unsupported_response"),
    (_completion(" \n"), "empty_response"),
    (_completion(None, "length"), "empty_response"),
])
def test_unusable_model_outputs_are_explicit_failures(body, code, request_data):
    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=body) if isinstance(body, str) else httpx2.Response(200, json=body)

    provider = get_configured_model_provider(
        Settings(_env_file=None, model_provider="ollama", model_name="local:test"),
        transport=httpx2.MockTransport(handler),
    )
    with pytest.raises(ModelProviderError) as error:
        provider.generate(request_data)
    assert error.value.code == code
    assert "Sensitive refusal text" not in str(error.value)


def test_model_request_rejects_empty_messages_and_bad_token_limits():
    with pytest.raises(ValidationError):
        ModelMessage(role="user", content=" \n")
    with pytest.raises(ValidationError):
        ModelRequest(messages=())
    with pytest.raises(ValidationError):
        ModelRequest(messages=(ModelMessage(role="user", content="test"),), max_output_tokens=0)
