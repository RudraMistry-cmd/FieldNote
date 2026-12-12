from collections.abc import Iterator
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.routes.research import get_research_job_service
from app.main import app
from app.models import ResearchRequest, ResearchResult, ResearchStatus, Source
from app.services.research_jobs import PersistentResearchJobStore, ResearchJobService

client = TestClient(app)
_TERMINAL_STATUSES = {
    ResearchStatus.COMPLETED,
    ResearchStatus.PARTIAL,
    ResearchStatus.FAILED,
    ResearchStatus.CANCELLED,
}


def wait_for_terminal_job(job_id: str, *, timeout_seconds: float = 5.0) -> dict[str, Any]:
    deadline = monotonic() + timeout_seconds
    while True:
        response = client.get(f"/research/{job_id}")
        assert response.status_code == 200
        body = response.json()
        status = body["status"]
        if status in _TERMINAL_STATUSES:
            return body
        if monotonic() >= deadline:
            pytest.fail(f"Job {job_id} did not reach a terminal state within {timeout_seconds}s (last status: {status}).")


class CollectionRunner:
    def run(self, request: ResearchRequest) -> ResearchResult:
        return ResearchResult(
            status=ResearchStatus.PARTIAL,
            sources=[Source(url="https://example.org", title=request.question, extracted_text="Collected text.")],
            error="Source text is available.",
        )


@pytest.fixture(autouse=True)
def isolated_job_service(tmp_path: Path) -> Iterator[ResearchJobService]:
    service = ResearchJobService(
        store=PersistentResearchJobStore(tmp_path / "jobs.sqlite3"),
        runner=CollectionRunner(),
    )
    app.dependency_overrides[get_research_job_service] = lambda: service
    try:
        yield service
    finally:
        app.dependency_overrides.pop(get_research_job_service, None)


def test_create_research_job_returns_id_and_status() -> None:
    response = client.post(
        "/research",
        json={"question": "How does local AI differ from cloud AI?"},
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"job_id", "status"}
    assert UUID(body["job_id"])
    assert body["status"] in {ResearchStatus.QUEUED, ResearchStatus.RUNNING}


def test_get_research_job_returns_the_collected_source() -> None:
    created = client.post(
        "/research",
        json={"question": "How does local AI differ from cloud AI?"},
    ).json()

    body = wait_for_terminal_job(created["job_id"])
    assert body["job_id"] == created["job_id"]
    assert body["status"] == "partial"
    assert body["error"] == "Source text is available."
    assert body["result"]["answer"] is None
    assert body["result"]["sources"][0]["extracted_text"] == "Collected text."
    assert body["request"]["question"] == "How does local AI differ from cloud AI?"
    assert body["created_at"] <= body["updated_at"]


def test_job_status_redacts_attachment_contents_but_keeps_metadata() -> None:
    created = client.post("/research", json={
        "question": "Summarize the attached notes.",
        "attachments": [{"kind": "file", "name": "notes.txt", "mime_type": "text/plain",
                         "content_text": "Private attached passage."}],
    }).json()
    service = app.dependency_overrides[get_research_job_service]()
    service.run_job(UUID(created["job_id"]))

    response = client.get(f"/research/{created['job_id']}")
    assert response.status_code == 200
    body = response.json()
    assert body["request"]["attachments"] == [{
        "kind": "file", "name": "notes.txt", "mime_type": "text/plain", "size_bytes": None, "url": None,
    }]
    assert "Private attached passage" not in response.text


def test_list_research_jobs_returns_newest_first_with_a_limit() -> None:
    first = client.post("/research", json={"question": "First question?"}).json()
    second = client.post("/research", json={"question": "Second question?"}).json()

    response = client.get("/research?limit=1")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["job_id"] == second["job_id"]
    assert body[0]["request"]["question"] == "Second question?"


def test_list_research_jobs_rejects_invalid_limits() -> None:
    assert client.get("/research?limit=0").status_code == 422
    assert client.get("/research?limit=101").status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"question": ""},
        {"question": "   "},
        {"question": None},
        {"question": 42},
        {"question": "Valid question?", "unexpected": True},
    ],
)
def test_invalid_research_requests_are_rejected(payload: dict[str, object]) -> None:
    response = client.post("/research", json=payload)

    assert response.status_code == 422


def test_research_request_body_limit_rejects_oversized_uploads() -> None:
    response = client.post("/research", content=b"{" + b" " * (14 * 1024 * 1024),
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_unknown_research_job_returns_404() -> None:
    response = client.get(f"/research/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Research job not found"}


def test_research_jobs_remain_isolated() -> None:
    first = client.post("/research", json={"question": "First question?"}).json()
    second = client.post("/research", json={"question": "Second question?"}).json()

    assert first["job_id"] != second["job_id"]

    first_job = wait_for_terminal_job(first["job_id"])
    second_job = wait_for_terminal_job(second["job_id"])

    assert first_job["job_id"] == first["job_id"]
    assert second_job["job_id"] == second["job_id"]
    assert first_job["result"]["sources"][0]["title"] == "First question?"
    assert second_job["result"]["sources"][0]["title"] == "Second question?"
