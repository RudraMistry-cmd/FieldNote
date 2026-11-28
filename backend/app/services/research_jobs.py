import logging
from datetime import UTC, datetime
from threading import Lock
from typing import Protocol
from uuid import UUID, uuid4

from app.execution import ConfiguredResearchRunner

from app.models.research import (
    ResearchJob,
    ResearchProgress,
    ResearchRequest,
    ResearchResult,
    ResearchStatus,
)

_LOG = logging.getLogger(__name__)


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

    def remove(self, job_id: UUID) -> None:
        ...

    def list(self, limit: int = 50) -> list[ResearchJob]:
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

    def remove(self, job_id: UUID) -> None:
        if self._jobs.pop(job_id, None) is None:
            raise ResearchJobNotFoundError(job_id)

    def list(self, limit: int = 50) -> list[ResearchJob]:
        return [job for job in reversed(list(self._jobs.values())) if not job.archived][:limit]

    def clear(self) -> None:
        self._jobs.clear()


class ResearchRunner(Protocol):
    """Executes a research request and returns its result."""

    def run(self, request: ResearchRequest) -> ResearchResult:
        ...


class ResearchJobService:
    """Creates, stores, and runs research jobs."""

    def __init__(
        self,
        store: ResearchJobStore | None = None,
        runner: ResearchRunner | None = None,
    ) -> None:
        self._store = store if store is not None else InMemoryResearchJobStore()
        self._runner = runner if runner is not None else ConfiguredResearchRunner()
        self._start_lock = Lock()

    def create_job(self, request: ResearchRequest) -> ResearchJob:
        job = ResearchJob(job_id=uuid4(), request=request)
        self._store.add(job)
        return job

    def get_job(self, job_id: UUID) -> ResearchJob:
        job = self._store.get(job_id)
        if job is None:
            raise ResearchJobNotFoundError(job_id)
        return job

    def list_jobs(self, limit: int = 50) -> list[ResearchJob]:
        return self._store.list(limit)

    def rename_job(self, job_id: UUID, task_name: str) -> ResearchJob:
        job = self.get_job(job_id)
        updated = job.model_copy(update={"task_name": task_name.strip(), "updated_at": datetime.now(UTC)})
        self._store.replace(updated)
        return updated

    def archive_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        updated = job.model_copy(update={"archived": True, "updated_at": datetime.now(UTC)})
        self._store.replace(updated)
        return updated

    def delete_job(self, job_id: UUID) -> None:
        self._store.remove(job_id)

    def run_job(self, job_id: UUID) -> ResearchJob:
        with self._start_lock:
            job = self.get_job(job_id)
            if job.status is not ResearchStatus.QUEUED:
                return job
            running_job = job.model_copy(update={
                "status": ResearchStatus.RUNNING,
                "updated_at": datetime.now(UTC),
                "progress": ResearchProgress(
                    stage="starting", message="Starting research.", completed_steps=0,
                ),
            })
            self._store.replace(running_job)

        def report(stage: str, message: str, query: str | None = None, url: str | None = None) -> None:
            current = self.get_job(job_id)
            previous = current.progress
            event = {
                "stage": stage, "message": message, "query": query, "url": url,
            }
            events = [*previous.events, event][-64:]
            progress = ResearchProgress(
                stage=stage,
                message=message,
                completed_steps=previous.completed_steps + 1,
                total_steps=previous.total_steps,
                events=events,
            )
            update = {"progress": progress, "updated_at": datetime.now(UTC)}
            prefix = "Research plan created: "
            if stage == "planning" and message.startswith(prefix) and message.endswith("."):
                title = message[len(prefix):-1].strip()
                if title:
                    update["task_name"] = title
            self._store.replace(current.model_copy(update=update))

        try:
            if hasattr(self._runner, "run_with_progress"):
                result = self._runner.run_with_progress(running_job.request, report)  # type: ignore[attr-defined]
            else:
                result = self._runner.run(running_job.request)
        except Exception as exc:
            _LOG.error("Research runner failed unexpectedly (%s).", type(exc).__name__)
            failed_job = self.get_job(job_id).model_copy(
                update={
                    "status": ResearchStatus.FAILED,
                    "error": "Research stopped because of an unexpected backend error.",
                    "progress": self.get_job(job_id).progress.model_copy(update={
                        "stage": "failed", "message": "Research stopped unexpectedly.",
                    }),
                    "updated_at": datetime.now(UTC),
                }
            )
            self._store.replace(failed_job)
            return failed_job

        finished_job = self.get_job(job_id).model_copy(
            update={
                "status": result.status,
                "task_name": result.task_name,
                "result": result,
                "error": result.error,
                "progress": self.get_job(job_id).progress.model_copy(update={
                    "stage": "completed" if result.status is ResearchStatus.COMPLETED else result.status.value,
                    "message": "Research completed." if result.status is ResearchStatus.COMPLETED else (result.error or "Research finished with limitations."),
                }),
                "updated_at": datetime.now(UTC),
            }
        )
        self._store.replace(finished_job)
        return finished_job

    def submit_job(self, request: ResearchRequest) -> ResearchJob:
        job = self.create_job(request)
        return self.run_job(job.job_id)
