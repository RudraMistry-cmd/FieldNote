import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Environment, Settings
from app.models import (
    Finding,
    ResearchRequest,
    ResearchResult,
    ResearchStatus,
    Source,
    SourceReference,
)


@pytest.fixture(autouse=True)
def isolate_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.upper().startswith("WRA_"):
            monkeypatch.delenv(key, raising=False)


def _source_reference() -> SourceReference:
    return SourceReference(url="https://example.com", source_id="src-1")


def test_research_request_accepts_and_strips_question() -> None:
    request = ResearchRequest(question="  How does local AI differ from cloud AI?  ")
    assert request.question == "How does local AI differ from cloud AI?"


def test_search_and_response_languages_are_independent_and_validated():
    request = ResearchRequest(question="¿Qué es SQLite?", language="es", response_language="hi")
    assert request.language == "es"
    assert request.response_language == "hi"
    assert ResearchRequest(question="What is SQLite?", response_language="auto").response_language == "auto"
    with pytest.raises(ValidationError, match="response_language"):
        ResearchRequest(question="What is SQLite?", response_language="English")


@pytest.mark.parametrize("question", ["", "   ", "\n\t  \n"])
def test_research_request_rejects_blank_questions(question: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        ResearchRequest(question=question)

    assert "question" in str(exc_info.value)


def test_research_status_accepts_lifecycle_values() -> None:
    expected = {"queued", "running", "completed", "failed", "partial", "paused", "cancelled"}
    assert {status.value for status in ResearchStatus} == expected

    for value in expected:
        assert ResearchStatus(value).value == value


def test_research_status_rejects_unknown_value() -> None:
    with pytest.raises(ValueError):
        ResearchStatus("unknown")

    with pytest.raises(ValidationError):
        ResearchResult(status="unknown")


def test_source_accepts_valid_url_and_defaults() -> None:
    source = Source(url="https://example.com/article", title="Example article")

    assert str(source.url) == "https://example.com/article"
    assert source.source_id is None
    assert source.snippet is None
    assert source.extracted_text is None
    assert source.content_type is None
    assert source.retrieved_at is None
    assert source.canonical_url is None


@pytest.mark.parametrize("url", ["not-a-url", "example.com", "ftp://example.com/file", "https://"])
def test_source_rejects_invalid_urls(url: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Source(url=url, title="Example")

    assert "url" in str(exc_info.value)


def test_finding_accepts_valid_text_and_confidence() -> None:
    finding = Finding(
        text="  Local models can run on-device.  ",
        sources=[_source_reference()],
        excerpt="Runs locally.",
        confidence=0.7,
    )

    assert finding.text == "Local models can run on-device."
    assert finding.confidence == 0.7


@pytest.mark.parametrize("text", ["", "   "])
def test_finding_rejects_blank_text(text: str) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Finding(text=text, sources=[_source_reference()])

    assert "text" in str(exc_info.value)


def test_finding_requires_at_least_one_source() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Finding(text="A claim", sources=[])

    assert "sources" in str(exc_info.value)


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_finding_rejects_out_of_bounds_confidence(confidence: float) -> None:
    with pytest.raises(ValidationError) as exc_info:
        Finding(text="A claim", sources=[_source_reference()], confidence=confidence)

    assert "confidence" in str(exc_info.value)


@pytest.mark.parametrize("confidence", [0.0, 1.0])
def test_finding_accepts_confidence_bounds(confidence: float) -> None:
    finding = Finding(text="A claim", sources=[_source_reference()], confidence=confidence)
    assert finding.confidence == confidence


def test_research_result_serializes_nested_models() -> None:
    source = Source(
        url="https://example.com/research",
        title="Research",
        source_id="src-1",
        retrieved_at=datetime(2026, 1, 1, tzinfo=UTC),
        canonical_url="https://example.com/research",
    )
    finding = Finding(
        text="Local inference is private.",
        sources=[SourceReference(url=source.url, source_id="src-1")],
        excerpt="Inference stays on device.",
        confidence=0.8,
    )
    result = ResearchResult(
        status=ResearchStatus.COMPLETED,
        answer="Local inference keeps data on device.",
        sources=[source],
        findings=[finding],
        completed_at=datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
    )

    payload = result.model_dump(mode="json")

    assert payload["status"] == "completed"
    assert payload["sources"][0]["url"] == "https://example.com/research"
    assert payload["findings"][0]["sources"][0]["source_id"] == "src-1"
    assert payload["completed_at"].startswith("2026-01-01T12:00:00")

    assert ResearchResult.model_validate(payload) == result


def test_settings_defaults_without_credentials() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "Web Research Agent"
    assert settings.environment is Environment.DEVELOPMENT
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.search_provider is None
    assert settings.local_model_endpoint is None
    assert settings.cloud_model_api_key is None


def test_settings_apply_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_APP_NAME", "Test Agent")
    monkeypatch.setenv("WRA_ENVIRONMENT", "production")
    monkeypatch.setenv("WRA_HOST", "0.0.0.0")
    monkeypatch.setenv("WRA_PORT", "9100")
    monkeypatch.setenv("WRA_SEARCH_PROVIDER", "searxng")
    monkeypatch.setenv("WRA_LOCAL_MODEL_ENDPOINT", "http://localhost:11434/v1")
    monkeypatch.setenv("WRA_CLOUD_MODEL_API_KEY", "test-secret-key")

    settings = Settings(_env_file=None)

    assert settings.app_name == "Test Agent"
    assert settings.environment is Environment.PRODUCTION
    assert settings.host == "0.0.0.0"
    assert settings.port == 9100
    assert settings.search_provider == "searxng"
    assert str(settings.local_model_endpoint) == "http://localhost:11434/v1"
    assert settings.cloud_model_api_key is not None
    assert settings.cloud_model_api_key.get_secret_value() == "test-secret-key"


def test_settings_redact_secret_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_CLOUD_MODEL_API_KEY", "test-secret-key")

    settings = Settings(_env_file=None)

    assert "test-secret-key" not in repr(settings)
    assert "test-secret-key" not in settings.model_dump_json()
    assert "**********" in settings.model_dump_json()


def test_settings_load_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text('WRA_APP_NAME="File Agent"\nWRA_PORT=9200\n', encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "File Agent"
    assert settings.port == 9200


def test_settings_reject_invalid_model_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_LOCAL_MODEL_ENDPOINT", "not-a-url")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "local_model_endpoint" in str(exc_info.value).lower()


def test_settings_reject_invalid_port(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_PORT", "70000")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "port" in str(exc_info.value).lower()
    assert "65535" in str(exc_info.value)


def test_settings_reject_invalid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_ENVIRONMENT", "staging")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert "environment" in str(exc_info.value).lower()


def test_settings_ignore_blank_optional_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WRA_CLOUD_MODEL_API_KEY", "")
    monkeypatch.setenv("WRA_LOCAL_MODEL_ENDPOINT", "")

    settings = Settings(_env_file=None)

    assert settings.cloud_model_api_key is None
    assert settings.local_model_endpoint is None
