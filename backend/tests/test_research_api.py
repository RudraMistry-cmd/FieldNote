from collections.abc import Iterator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.routes.research import get_research_job_service
from app.main import app
from app.models import ResearchRequest, ResearchResult, ResearchStatus, Source
from app.services.research_jobs import ResearchJobService

client = TestClient(app)


class CollectionRunner:
    def run(self, request: ResearchRequest) -> ResearchResult:
        return ResearchResult(
            status=ResearchStatus.PARTIAL,
            sources=[Source(url="https://example.org", title=request.question, extracted_text="Collected text.")],
            error="Source text is available.",
        )


@pytest.fixture(autouse=True)
def isolated_job_service() -> Iterator[ResearchJobService]:
    service = ResearchJobService(runner=CollectionRunner())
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
    assert body["status"] == "queued"


def test_get_research_job_returns_the_collected_source() -> None:
    created = client.post(
        "/research",
        json={"question": "How does local AI differ from cloud AI?"},
    ).json()

    response = client.get(f"/research/{created['job_id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == created["job_id"]
    assert body["status"] == "partial"
    assert body["error"] == "Source text is available."
    assert body["result"]["answer"] is None
    assert body["result"]["sources"][0]["extracted_text"] == "Collected text."
    assert body["request"]["question"] == "How does local AI differ from cloud AI?"
    assert body["created_at"] <= body["updated_at"]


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


def test_unknown_research_job_returns_404() -> None:
    response = client.get(f"/research/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Research job not found"}


def test_research_jobs_remain_isolated() -> None:
    first = client.post("/research", json={"question": "First question?"}).json()
    second = client.post("/research", json={"question": "Second question?"}).json()

    assert first["job_id"] != second["job_id"]

    first_response = client.get(f"/research/{first['job_id']}")
    second_response = client.get(f"/research/{second['job_id']}")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json()["job_id"] == first["job_id"]
    assert second_response.json()["job_id"] == second["job_id"]
    assert first_response.json()["result"]["sources"][0]["title"] == "First question?"
    assert second_response.json()["result"]["sources"][0]["title"] == "Second question?"
