from uuid import uuid4
from threading import Event
from time import monotonic

import pytest

from app.models import ResearchJob, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    InMemoryResearchJobStore,
    PersistentResearchJobStore,
    ResearchJobNotFoundError,
    ResearchJobService,
    ResearchJobWorker,
)


def _request(question: str = "How does local AI differ from cloud AI?") -> ResearchRequest:
    return ResearchRequest(question=question)


def test_persistent_store_round_trips_complete_jobs(tmp_path):
    path = tmp_path / "research-jobs.json"
    job = ResearchJob(job_id=uuid4(), request=_request(), task_name="Saved research", archived=True,
                      status=ResearchStatus.PARTIAL,
                      result=ResearchResult(status=ResearchStatus.PARTIAL, answer="Evidence-backed answer"))
    first = PersistentResearchJobStore(path)
    first.add(job)

    second = PersistentResearchJobStore(path)
    restored = second.get(job.job_id)

    assert restored == job
    assert second.list() == []
    assert second.list(include_archived=True) == [job]


class TestRunner:
    __test__ = False

    def run(self, request: ResearchRequest) -> ResearchResult:
        return ResearchResult(status=ResearchStatus.COMPLETED, answer=request.question)


@pytest.fixture
def service() -> ResearchJobService:
    return ResearchJobService(
        store=InMemoryResearchJobStore(),
        runner=TestRunner(),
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


def test_terminal_job_is_not_run_again(service: ResearchJobService) -> None:
    job = service.submit_job(_request())
    assert service.run_job(job.job_id) is job


def test_submit_job_completes_with_runner_result(
    service: ResearchJobService,
) -> None:
    job = service.submit_job(_request())

    assert job.status is ResearchStatus.COMPLETED
    assert job.error is None
    assert job.result is not None
    assert job.result.status is ResearchStatus.COMPLETED
    assert job.result.answer == job.request.question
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
    service = ResearchJobService(store=store, runner=TestRunner())

    job = service.submit_job(_request())

    assert store.statuses == [ResearchStatus.RUNNING, ResearchStatus.COMPLETED]
    assert job.status is ResearchStatus.COMPLETED


def test_progress_runner_updates_live_trace() -> None:
    class ProgressRunner:
        def run_with_progress(self, request: ResearchRequest, progress) -> ResearchResult:
            progress("searching", "Searching for sources.", "example query", None)
            progress("retrieving", "Retrieved a source.", None, "https://example.com")
            return ResearchResult(status=ResearchStatus.COMPLETED, answer=request.question)

    service = ResearchJobService(runner=ProgressRunner())
    job = service.submit_job(_request())

    assert job.progress.stage == "completed"
    assert job.progress.completed_steps == 2
    assert [event.stage for event in job.progress.events] == ["searching", "retrieving"]
    assert job.progress.events[0].query == "example query"
    assert job.progress.events[1].url == "https://example.com"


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


def test_runner_failure_is_recorded(caplog) -> None:
    class FailingRunner:
        def run(self, request: ResearchRequest) -> ResearchResult:
            raise RuntimeError("private-test-value")

    service = ResearchJobService(runner=FailingRunner())

    job = service.submit_job(_request())

    assert job.status is ResearchStatus.FAILED
    assert job.result.diagnostic.code == "execution_error"
    assert job.progress.diagnostic.stage == "planning"
    assert "type=RuntimeError" in caplog.text
    assert "test_research_jobs.py" in caplog.text
    assert "private-test-value" not in caplog.text + job.model_dump_json()


def test_worker_drains_durable_queued_jobs() -> None:
    completed = Event()

    class WorkerRunner:
        def run(self, request: ResearchRequest) -> ResearchResult:
            completed.set()
            return ResearchResult(status=ResearchStatus.COMPLETED, answer=request.question)

    service = ResearchJobService(store=InMemoryResearchJobStore(), runner=WorkerRunner())
    job = service.create_job(_request("Run this after startup?"))
    worker = ResearchJobWorker(service, poll_seconds=0.01)
    worker.start()
    try:
        assert completed.wait(1.0)
        deadline = monotonic() + 1.0
        while service.get_job(job.job_id).status is ResearchStatus.QUEUED and monotonic() < deadline:
            completed.wait(0.01)
        assert service.get_job(job.job_id).status is ResearchStatus.COMPLETED
    finally:
        worker.stop()
