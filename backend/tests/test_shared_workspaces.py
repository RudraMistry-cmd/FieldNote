import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.evidence import EvidenceAssessment, EvidenceReport, EvidenceStatus
from app.models.research import ResearchResult, ResearchStatus
from app.models.source import Source, SourceReference
from app.workspace_admin import export_workspace, initialize, restore_workspace

ORIGIN = "https://fieldnote.example"


def make_profile(root: Path, name: str):
    directory = root / name
    initialize(name, directory)
    token = token_urlsafe(32)
    settings = Settings(_env_file=None, environment="production", shared_workspace=name,
                        shared_token=token, shared_data_dir=directory, cors_origins=ORIGIN)
    return settings, {"X-Fieldnote-Workspace": name, "Authorization": f"Bearer {token}"}


def recorded_evidence():
    excerpt = "SQLite serializes writes to a database file."
    source = Source(source_id="sqlite", url="https://sqlite.org/isolation.html",
                    title="SQLite isolation", extracted_text=excerpt, retrieved_at=datetime.now(UTC))
    return ResearchResult(status=ResearchStatus.COMPLETED, sources=[source], evidence=EvidenceReport(
        assessments=[EvidenceAssessment(claim=excerpt, status=EvidenceStatus.VERIFIED,
            sources=[SourceReference(source_id="sqlite", url=source.url)], direct_support=True,
            excerpts=[excerpt], rationale="Exact passage", independent_source_count=1)],
    ))


def test_shared_fail_closed_without_provisioned_profile(tmp_path):
    settings = Settings(_env_file=None, environment="production")
    with pytest.raises(RuntimeError):
        create_app(settings)
    profile, _ = make_profile(tmp_path, "alice")
    with pytest.raises(RuntimeError):
        create_app(profile.model_copy(update={"cors_origins": "*"}))
    with pytest.raises(RuntimeError):
        create_app(profile.model_copy(update={"shared_workspace": "bob"}))


def test_private_workspaces_segregate_ids_and_exports(tmp_path):
    alice_settings, alice = make_profile(tmp_path, "alice")
    bob_settings, bob = make_profile(tmp_path, "bob")
    alice_app = create_app(alice_settings)
    alice_client = TestClient(alice_app, headers=alice)
    bob_client = TestClient(create_app(bob_settings), headers=bob)
    assert alice_client.get("/v1/workspace").json() == {"workspace": "alice"}
    assert bob_client.get("/v1/workspace").json() == {"workspace": "bob"}
    assert bob_client.get("/research", headers=alice).status_code == 401
    assert alice_client.get("/settings/model").status_code == 404
    assert alice_client.get("/health").json() == {"status": "ok"}
    assert TestClient(alice_app).get("/v1/projects").status_code == 401
    conversation = alice_client.post("/v1/conversations", json={"title": "Alice conversation"}).json()["id"]
    project = alice_client.post("/v1/projects", json={"title": "Alice project"}).json()["id"]
    memory = alice_client.post(f"/v1/projects/{project}/memory", json={"text": "Alice memory"}).json()["id"]
    monitor = alice_client.post("/v1/monitors", json={"title": "Alice policy", "kind": "source",
        "target": "https://example.org/", "cadence": "daily", "opted_in": True, "project_id": project}).json()["id"]
    analysis = alice_client.post("/v1/analysis", json={"title": "Alice analysis", "kind": "comparison"}).json()["id"]
    assert alice_client.post(f"/v1/analysis/{analysis}/artifacts").status_code == 201
    workflow = alice_client.post("/v1/workflows", json={"workflow_type": "technical_teardown",
        "objective": {"question": "What does SQLite serialize?", "scope": "Public docs"}}).json()["id"]
    job = alice_client.post("/research", json={"question": "What does SQLite serialize?"}).json()["job_id"]
    assert alice_client.get(f"/research/{job}").json()["status"] == "queued"
    alice_app.state.research_service.graph.ingest_research(recorded_evidence())
    claim = alice_client.get("/v1/graph/claims").json()[0]["id"]
    for path in (f"/v1/conversations/{conversation}", f"/v1/projects/{project}",
                 f"/v1/analysis/{analysis}", f"/v1/workflows/{workflow}", f"/v1/graph/claims/{claim}",
                 f"/research/{job}", f"/v1/monitors/{monitor}/checks"):
        assert alice_client.get(path).status_code == 200
        assert bob_client.get(path).status_code == 404
    assert bob_client.delete(f"/v1/projects/{project}/memory/{memory}").status_code == 404
    assert not bob_client.get("/v1/analysis/artifacts/list").json()
    assert not bob_client.get("/v1/monitors").json()
    destination = tmp_path / "alice-export.sqlite3"
    export_workspace(alice_settings.shared_data_dir, destination)
    restored, restored_headers = make_profile(tmp_path / "recovery", "alice")
    restore_workspace(destination, restored.shared_data_dir)
    recovered = TestClient(create_app(restored), headers=restored_headers)
    record = recovered.get(f"/v1/graph/claims/{claim}").json()
    assert record["evidence"][0]["source_url"] == "https://sqlite.org/isolation.html"
    assert record["evidence"][0]["excerpt"] == "SQLite serializes writes to a database file."
    assert recovered.get(f"/research/{job}").json()["status"] == "queued"
    wrong, _ = make_profile(tmp_path / "recovery", "carol")
    with pytest.raises(ValueError, match="does not match"):
        restore_workspace(destination, wrong.shared_data_dir)


def test_conversation_delete_does_not_purge_job_snapshot_or_prior_export(tmp_path):
    """Document the current delete/backup boundary without touching user data."""
    settings, headers = make_profile(tmp_path, "retention")
    client = TestClient(create_app(settings), headers=headers)
    conversation = client.post("/v1/conversations", json={"title": "Retention check"}).json()["id"]
    question = "What does a private research question retain?"
    sent = client.post(f"/v1/conversations/{conversation}/messages", json={"text": question})
    assert sent.status_code == 201
    job_id = sent.json()["messages"][-1]["research_run_id"]
    followup = client.post(f"/v1/conversations/{conversation}/messages", json={"text": "Why?"})
    assert followup.status_code == 201
    followup_job = followup.json()["messages"][-1]["research_run_id"]
    assert question in client.get(f"/research/{followup_job}").json()["request"]["prior_user_questions"]
    before_delete = tmp_path / "before-delete.sqlite3"
    export_workspace(settings.shared_data_dir, before_delete)

    assert client.delete(f"/v1/conversations/{conversation}").status_code == 204
    assert client.get(f"/v1/conversations/{conversation}").status_code == 404
    assert client.get(f"/research/{job_id}").json()["request"]["question"] == question
    assert question in client.get(f"/research/{followup_job}").json()["request"]["prior_user_questions"]
    with sqlite3.connect(settings.shared_data_dir / "workspace.sqlite3") as connection:
        assert connection.execute("SELECT COUNT(*) FROM conversation_messages WHERE conversation_id=?", (conversation,)).fetchone()[0] == 0

    after_delete = tmp_path / "after-delete.sqlite3"
    export_workspace(settings.shared_data_dir, after_delete)
    for backup in (before_delete, after_delete):
        recovered, recovered_headers = make_profile(tmp_path / backup.stem, "retention")
        restore_workspace(backup, recovered.shared_data_dir)
        restored_client = TestClient(create_app(recovered), headers=recovered_headers)
        assert restored_client.get(f"/research/{job_id}").json()["request"]["question"] == question
        assert question in restored_client.get(f"/research/{followup_job}").json()["request"]["prior_user_questions"]
    restored_before, restored_headers = make_profile(tmp_path / "restore-before", "retention")
    restore_workspace(before_delete, restored_before.shared_data_dir)
    assert TestClient(create_app(restored_before), headers=restored_headers).get(
        f"/v1/conversations/{conversation}"
    ).status_code == 200


def test_project_delete_revokes_scoped_conversation_detail_but_preserves_attached_global(tmp_path):
    settings, headers = make_profile(tmp_path, "project-delete")
    client = TestClient(create_app(settings), headers=headers)
    project = client.post("/v1/projects", json={"title": "Private project"}).json()["id"]
    global_id = client.post("/v1/conversations", json={"title": "Existing global"}).json()["id"]
    assert client.post(f"/v1/projects/{project}/conversations", json={"conversation_id": global_id}).status_code == 200
    owned_id = client.post("/v1/conversations", json={"title": "Project thread"}).json()["id"]
    sent = client.post(f"/v1/conversations/{owned_id}/messages", json={
        "text": "Private project question", "project_id": project,
    })
    assert sent.status_code == 201
    job_id = sent.json()["messages"][-1]["research_run_id"]

    assert client.delete(f"/v1/projects/{project}").status_code == 204
    assert client.get(f"/v1/projects/{project}").status_code == 404
    assert client.get(f"/v1/conversations/{owned_id}").status_code == 404
    assert client.get(f"/v1/conversations/{global_id}").status_code == 200
    assert [item["id"] for item in client.get("/v1/conversations").json()] == [global_id]
    assert client.get(f"/research/{job_id}").json()["request"]["question"] == "Private project question"


def test_shared_request_body_cors_rate_and_queue_bounds(tmp_path):
    profile, headers = make_profile(tmp_path, "alice")
    app = create_app(profile)
    client = TestClient(app, headers=headers)
    preflight = {
        "Origin": ORIGIN, "Access-Control-Request-Method": "PUT",
        "Access-Control-Request-Headers": "authorization, content-type, x-fieldnote-workspace",
    }
    public = TestClient(app)
    response = public.options("/v1/projects", headers=preflight)
    assert response.status_code == 200 and response.headers["access-control-allow-origin"] == ORIGIN
    assert public.options("/v1/projects", headers={**preflight, "Origin": "https://other.example"}).status_code == 400
    oversized = client.post("/research", content=b"x" * 66000)
    assert oversized.status_code == 413 and "x" * 50 not in oversized.text
    rejected = client.post("/research", json={"question": "", "api_key": "redaction-check-875"})
    assert rejected.status_code == 422 and "redaction-check-875" not in rejected.text
    for index in range(6):
        assert client.post("/research", json={"question": f"Question {index}"}).status_code == 201
    assert client.post("/research", json={"question": "Over capacity"}).status_code == 429
    conversation = client.post("/v1/conversations", json={}).json()["id"]
    assert client.post(f"/v1/conversations/{conversation}/messages", json={"text": "More work"}).status_code == 429
    assert not client.get(f"/v1/conversations/{conversation}").json()["messages"]
    for _ in range(60):
        response = public.get("/v1/projects")
    assert response.status_code == 401
    assert public.get("/v1/projects").status_code == 429
    assert client.get("/v1/projects").status_code == 200


def test_shared_worker_restarts_queued_job_and_enforces_exclusive_lifespan(tmp_path):
    profile, headers = make_profile(tmp_path, "alice")
    first = TestClient(create_app(profile), headers=headers)
    job = first.post("/research", json={"question": "Preserve queued work"}).json()["job_id"]
    calls = []

    class FixtureRunner:
        def run(self, request):
            calls.append(request.question)
            return ResearchResult(status=ResearchStatus.COMPLETED, answer="Fixture answer")

    restarted = create_app(profile)
    restarted.state.research_service._runner = FixtureRunner()
    with TestClient(restarted, headers=headers) as client:
        with pytest.raises(RuntimeError, match="active worker"):
            with TestClient(create_app(profile), headers=headers):
                pytest.fail("A second worker opened the same workspace")
        deadline = monotonic() + 3
        while monotonic() < deadline:
            if client.get(f"/research/{job}").json()["status"] == "completed":
                break
            sleep(.025)
        else:
            pytest.fail("The worker did not complete the persisted queued job")
    assert calls == ["Preserve queued work"]


def test_project_graph_detail_requires_scope_and_analysis_reopens(tmp_path):
    profile, headers = make_profile(tmp_path, "alice")
    application = create_app(profile)
    client = TestClient(application, headers=headers)
    first = client.post("/v1/projects", json={"title": "First project"}).json()["id"]
    second = client.post("/v1/projects", json={"title": "Second project"}).json()["id"]
    application.state.research_service.graph.ingest_research(recorded_evidence(), project_id=UUID(first))
    claim = client.get("/v1/graph/claims", params={"project_id": first}).json()[0]["id"]
    assert client.get(f"/v1/graph/claims/{claim}").status_code == 404
    assert client.get(f"/v1/graph/claims/{claim}/evidence", params={"project_id": second}).status_code == 404
    assert client.get(f"/v1/graph/claims/{claim}", params={"project_id": first}).status_code == 200
    assert not client.get("/v1/graph/lineage").json()
    assert len(client.get("/v1/graph/lineage", params={"project_id": first}).json()) == 1
    item = client.post("/v1/analysis", json={"title": "First project comparison", "kind": "comparison",
                                            "project_id": first, "claim_ids": [claim]}).json()
    assert client.get(f"/v1/analysis/{item['id']}").status_code == 404
    assert client.get(f"/v1/analysis/{item['id']}", params={"project_id": second}).status_code == 404
    assert client.get(f"/v1/analysis/{item['id']}", params={"project_id": first}).status_code == 200
