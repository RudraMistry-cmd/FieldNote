from uuid import uuid4

import pytest

from app.models import ResearchJob, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    PLACEHOLDER_ANSWER,
    InMemoryResearchJobStore,
    PlaceholderResearchRunner,
    ResearchJobNotFoundError,
    ResearchJobService,
)


def _request(question: str = "How does local AI differ from cloud AI?") -> ResearchRequest:
    return ResearchRequest(question=question)


@pytest.fixture
def service() -> ResearchJobService:
    return ResearchJobService(
        store=InMemoryResearchJobStore(),
        runner=PlaceholderResearchRunner(),
    )


def test_create_job_assigns_unique_ids_and_starts_queued(
    service: ResearchJobService,
) -> None:
    first = service.create_job(_request("First question?"))
    second = service.create_job(_request("Second question?"))

    assert first.job_id != second.job_id
    assert first.status is ResearchStatus.QUEUED
    assert second.status is ResearchStatus.QUEUED
    assert first.result is None
    assert service.get_job(first.job_id) == first
    assert service.get_job(second.job_id) == second


def test_placeholder_runner_returns_explicit_result() -> None:
    result = PlaceholderResearchRunner().run(_request())

    assert result.status is ResearchStatus.COMPLETED
    assert result.answer is not None
    assert result.answer == PLACEHOLDER_ANSWER
    assert "Placeholder result" in result.answer
    assert "not implemented yet" in result.answer
    assert result.sources == []
    assert result.findings == []
    assert result.completed_at is None


def test_submit_job_completes_with_placeholder_result(
    service: ResearchJobService,
) -> None:
    job = service.submit_job(_request())

    assert job.status is ResearchStatus.COMPLETED
    assert job.error is None
    assert job.result is not None
    assert job.result.status is ResearchStatus.COMPLETED
    assert job.result.answer == PLACEHOLDER_ANSWER
    assert service.get_job(job.job_id) == job


def test_run_job_marks_running_then_finished() -> None:
    class RecordingStore(InMemoryResearchJobStore):
        def __init__(self) -> None:
            super().__init__()
            self.statuses: list[ResearchStatus] = []

        def replace(self, job: ResearchJob) -> None:
            self.statuses.append(job.status)
            super().replace(job)

    store = RecordingStore()
    service = ResearchJobService(store=store, runner=PlaceholderResearchRunner())

    job = service.submit_job(_request())

    assert store.statuses == [ResearchStatus.RUNNING, ResearchStatus.COMPLETED]
    assert job.status is ResearchStatus.COMPLETED


def test_get_unknown_job_raises_clear_error(service: ResearchJobService) -> None:
    unknown_id = uuid4()

    with pytest.raises(ResearchJobNotFoundError) as exc_info:
        service.get_job(unknown_id)

    assert exc_info.value.job_id == unknown_id
    assert str(unknown_id) in str(exc_info.value)


def test_jobs_remain_isolated(service: ResearchJobService) -> None:
    first = service.create_job(_request("First question?"))
    second = service.create_job(_request("Second question?"))

    completed_first = service.run_job(first.job_id)
    queued_second = service.get_job(second.job_id)

    assert completed_first.status is ResearchStatus.COMPLETED
    assert queued_second.status is ResearchStatus.QUEUED
    assert queued_second.result is None

    completed_second = service.run_job(second.job_id)

    assert completed_second.request.question == "Second question?"
    assert service.get_job(first.job_id) == completed_first
    assert service.get_job(second.job_id) == completed_second


def test_runner_failure_is_recorded() -> None:
    class FailingRunner:
        def run(self, request: ResearchRequest) -> ResearchResult:
            raise RuntimeError("runner unavailable")

    service = ResearchJobService(runner=FailingRunner())

    job = service.submit_job(_request())

    assert job.status is ResearchStatus.FAILED
    assert job.result is None
    assert job.error is not None
    assert "runner unavailable" in job.error
