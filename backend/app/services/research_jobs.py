from typing import Protocol
from uuid import UUID, uuid4

from app.models.research import (
    ResearchJob,
    ResearchRequest,
    ResearchResult,
    ResearchStatus,
)

PLACEHOLDER_ANSWER = "Placeholder result: research execution is not implemented yet."


class ResearchJobNotFoundError(LookupError):
    """Raised when a research job cannot be found."""

    def __init__(self, job_id: UUID) -> None:
        self.job_id = job_id
        super().__init__(f"Research job '{job_id}' was not found")


class ResearchJobStore(Protocol):
    """Storage interface for research jobs."""

    def add(self, job: ResearchJob) -> None:
        ...

    def get(self, job_id: UUID) -> ResearchJob | None:
        ...

    def replace(self, job: ResearchJob) -> None:
        ...


class InMemoryResearchJobStore:
    """Process-local research job storage."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, ResearchJob] = {}

    def add(self, job: ResearchJob) -> None:
        if job.job_id in self._jobs:
            raise ValueError(f"Research job '{job.job_id}' already exists")
        self._jobs[job.job_id] = job

    def get(self, job_id: UUID) -> ResearchJob | None:
        return self._jobs.get(job_id)

    def replace(self, job: ResearchJob) -> None:
        if job.job_id not in self._jobs:
            raise ResearchJobNotFoundError(job.job_id)
        self._jobs[job.job_id] = job

    def clear(self) -> None:
        self._jobs.clear()


class ResearchRunner(Protocol):
    """Executes a research request and returns its result."""

    def run(self, request: ResearchRequest) -> ResearchResult:
        ...


class PlaceholderResearchRunner:
    """Deterministic runner used until real research execution exists."""

    def run(self, request: ResearchRequest) -> ResearchResult:
        return ResearchResult(
            status=ResearchStatus.COMPLETED,
            answer=PLACEHOLDER_ANSWER,
            sources=[],
            findings=[],
        )


class ResearchJobService:
    """Creates, stores, and runs research jobs."""

    def __init__(
        self,
        store: ResearchJobStore | None = None,
        runner: ResearchRunner | None = None,
    ) -> None:
        self._store = store if store is not None else InMemoryResearchJobStore()
        self._runner = runner if runner is not None else PlaceholderResearchRunner()

    def create_job(self, request: ResearchRequest) -> ResearchJob:
        job = ResearchJob(job_id=uuid4(), request=request)
        self._store.add(job)
        return job

    def get_job(self, job_id: UUID) -> ResearchJob:
        job = self._store.get(job_id)
        if job is None:
            raise ResearchJobNotFoundError(job_id)
        return job

    def run_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        running_job = job.model_copy(
            update={
                "status": ResearchStatus.RUNNING,
                "result": None,
                "error": None,
            }
        )
        self._store.replace(running_job)

        try:
            result = self._runner.run(running_job.request)
        except Exception as exc:
            failed_job = running_job.model_copy(
                update={
                    "status": ResearchStatus.FAILED,
                    "error": str(exc) or type(exc).__name__,
                }
            )
            self._store.replace(failed_job)
            return failed_job

        finished_job = running_job.model_copy(
            update={
                "status": result.status,
                "result": result,
                "error": result.error,
            }
        )
        self._store.replace(finished_job)
        return finished_job

    def submit_job(self, request: ResearchRequest) -> ResearchJob:
        job = self.create_job(request)
        return self.run_job(job.job_id)
