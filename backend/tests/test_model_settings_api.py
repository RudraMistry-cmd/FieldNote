import json

import pytest
from fastapi.testclient import TestClient

from app.core import model_preferences
from app.llm import get_configured_model_provider
from app.main import app

PATH = "/settings/model"
PREFERENCES = {
    "model_provider": "ollama",
    "model_name": "local:test",
    "model_timeout_seconds": 12,
    "search_provider": "auto",
    "research_timeout_seconds": 120,
    "research_max_searches": 6,
    "research_max_follow_up_searches": 2,
    "research_max_page_fetches": 5,
    "research_retry_attempts": 1,
}


@pytest.fixture
def local(tmp_path, monkeypatch):
    path = tmp_path / ".model-settings.json"
    monkeypatch.setattr(model_preferences, "MODEL_PREFERENCES_FILE", path)
    for name in ("PROVIDER", "NAME", "TIMEOUT_SECONDS"):
        monkeypatch.delenv("WRA_MODEL_" + name, raising=False)
    with TestClient(app, base_url="http://localhost:5173", client=("127.0.0.1", 50000)) as client:
        yield client, path


def _headers(client):
    response = client.get(PATH)
    assert response.status_code == 200
    return {"Origin": "http://localhost:5173", "X-Model-Settings-Token": response.json()["csrf_token"]}


def test_saved_preferences_override_environment_and_do_not_disclose_cloud_secrets(local, monkeypatch):
    client, path = local
    monkeypatch.setenv("WRA_MODEL_PROVIDER", "openai-compatible")
    monkeypatch.setenv("WRA_MODEL_NAME", "env-model")
    monkeypatch.setenv("WRA_CLOUD_MODEL_ENDPOINT", "https://example.org/private-path/v1")
    monkeypatch.setenv("WRA_CLOUD_MODEL_API_KEY", "test-hidden-key")
    before = client.get(PATH)
    assert before.json()["model_name"] == "env-model"
    assert before.json()["cloud_configured"] is True
    assert before.headers["Cache-Control"] == "no-store"

    updated = client.post(PATH, json=PREFERENCES, headers=_headers(client))
    assert updated.status_code == 200
    after = client.get(PATH)
    assert after.json()["model_name"] == "local:test"
    assert json.loads(path.read_text(encoding="utf-8")) == PREFERENCES
    settings = model_preferences.load_model_settings()
    assert settings.model_provider == "ollama"
    assert settings.model_timeout_seconds == 12
    assert settings.search_provider == "auto"
    assert settings.research_max_searches == 6
    assert get_configured_model_provider() is not None
    for response in (before, updated, after):
        assert "test-hidden-key" not in response.text
        assert "private-path" not in response.text


def test_remote_requests_and_cross_origin_writes_are_rejected(local):
    client, path = local
    with TestClient(app, base_url="http://localhost", client=("192.0.2.1", 50000)) as remote:
        assert remote.get(PATH).status_code == 403
    assert client.get(PATH, headers={"Host": "outside.example"}).status_code == 403
    headers = _headers(client)
    assert client.post(PATH, json=PREFERENCES).status_code == 403
    assert client.post(PATH, json=PREFERENCES, headers={**headers, "Origin": "http://elsewhere.example"}).status_code == 403
    assert not path.exists()


def test_unknown_fields_are_rejected_with_no_secret_echo(local):
    client, path = local
    response = client.post(PATH, json={**PREFERENCES, "api_key": "test-hidden-key"}, headers=_headers(client))
    assert response.status_code == 422
    assert "test-hidden-key" not in response.text
    assert not path.exists()


def test_search_preferences_can_be_saved_without_enabling_a_model(local):
    client, path = local
    preferences = {
        "model_provider": None,
        "model_name": None,
        "model_timeout_seconds": 60,
        "search_provider": "searxng",
        "searxng_url": "http://127.0.0.1:8080",
        "research_timeout_seconds": 180,
        "research_max_searches": 8,
        "research_max_follow_up_searches": 4,
        "research_max_page_fetches": 8,
        "research_retry_attempts": 1,
    }
    response = client.post(PATH, json=preferences, headers=_headers(client))
    assert response.status_code == 200
    assert response.json()["model_provider"] is None
    assert response.json()["search_provider"] == "searxng"
    assert json.loads(path.read_text(encoding="utf-8"))["searxng_url"] == "http://127.0.0.1:8080/"
