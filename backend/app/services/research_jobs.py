import logging
from datetime import UTC, datetime
from threading import Event, Lock, Thread, current_thread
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
from app.storage import ResearchJobConflictError, SqliteResearchJobStore
from app.services.graph import GraphService

_LOG = logging.getLogger(__name__)


class _ResearchPaused(Exception):
    """Internal signal that a runner must stop at its next progress checkpoint."""


class _ResearchCancelled(Exception):
    """Internal signal that a runner must stop at its next progress checkpoint."""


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

    def compare_and_set(self, job: ResearchJob, expected_revision: int) -> None:
        ...

    def remove(self, job_id: UUID) -> None:
        ...

    def list(self, limit: int = 50, include_archived: bool = False) -> list[ResearchJob]:
        ...

    def list_queued(self, limit: int = 50) -> list[ResearchJob]:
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
        if job.revision < self._jobs[job.job_id].revision:
            raise ResearchJobConflictError(f"Research job '{job.job_id}' has an obsolete revision.")
        self._jobs[job.job_id] = job

    def compare_and_set(self, job: ResearchJob, expected_revision: int) -> None:
        current = self._jobs.get(job.job_id)
        if current is None:
            raise ResearchJobNotFoundError(job.job_id)
        if current.revision != expected_revision:
            raise ResearchJobConflictError(f"Research job '{job.job_id}' changed while it was being updated.")
        self.replace(job)

    def remove(self, job_id: UUID) -> None:
        if self._jobs.pop(job_id, None) is None:
            raise ResearchJobNotFoundError(job_id)

    def list(self, limit: int = 50, include_archived: bool = False) -> list[ResearchJob]:
        return [job for job in reversed(list(self._jobs.values())) if include_archived or not job.archived][:limit]

    def list_queued(self, limit: int = 50) -> list[ResearchJob]:
        return [job for job in self._jobs.values() if job.status is ResearchStatus.QUEUED and not job.archived][:limit]

    def clear(self) -> None:
        self._jobs.clear()


class PersistentResearchJobStore(SqliteResearchJobStore):
    """Backward-compatible name for the SQLite research job repository."""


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
        self._store = store if store is not None else PersistentResearchJobStore()
        self._runner = runner if runner is not None else ConfiguredResearchRunner()
        self._graph = GraphService()
        self._start_lock = Lock()

    def _commit(self, current: ResearchJob, **updates: object) -> ResearchJob:
        updated = current.model_copy(update={
            **updates,
            "revision": current.revision + 1,
            "updated_at": datetime.now(UTC),
        })
        self._store.compare_and_set(updated, current.revision)
        return updated

    def create_job(self, request: ResearchRequest, parent_job_id: UUID | None = None) -> ResearchJob:
        job = ResearchJob(job_id=uuid4(), request=request, parent_job_id=parent_job_id)
        self._store.add(job)
        return job

    def get_job(self, job_id: UUID) -> ResearchJob:
        job = self._store.get(job_id)
        if job is None:
            raise ResearchJobNotFoundError(job_id)
        return job

    def list_jobs(self, limit: int = 50, include_archived: bool = False) -> list[ResearchJob]:
        return self._store.list(limit, include_archived)

    def list_queued_jobs(self, limit: int = 50) -> list[ResearchJob]:
        return self._store.list_queued(limit)

    def rename_job(self, job_id: UUID, task_name: str) -> ResearchJob:
        job = self.get_job(job_id)
        return self._commit(job, task_name=task_name.strip())

    def archive_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        return self._commit(job, archived=True)

    def restore_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        return self._commit(job, archived=False)

    def delete_job(self, job_id: UUID) -> None:
        self._store.remove(job_id)

    def run_job(self, job_id: UUID) -> ResearchJob:
        with self._start_lock:
            job = self.get_job(job_id)
            if job.status is not ResearchStatus.QUEUED:
                return job
            try:
                running_job = self._commit(
                    job,
                    status=ResearchStatus.RUNNING,
                    progress=ResearchProgress(stage="starting", message="Starting research.", completed_steps=0),
                )
            except ResearchJobConflictError:
                return self.get_job(job_id)

        def report(stage: str, message: str, query: str | None = None, url: str | None = None) -> None:
            current = self.get_job(job_id)
            if current.status is ResearchStatus.CANCELLED:
                raise _ResearchCancelled
            if current.status is ResearchStatus.PAUSED:
                raise _ResearchPaused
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
            update: dict[str, object] = {"progress": progress}
            prefix = "Research plan created: "
            if stage == "planning" and message.startswith(prefix) and message.endswith("."):
                title = message[len(prefix):-1].strip()
                if title:
                    update["task_name"] = title
            self._commit(current, **update)

        try:
            if hasattr(self._runner, "run_with_progress"):
                result = self._runner.run_with_progress(running_job.request, report)  # type: ignore[attr-defined]
            else:
                result = self._runner.run(running_job.request)
        except (_ResearchPaused, _ResearchCancelled):
            return self.get_job(job_id)
        except Exception as exc:
            _LOG.error("Research runner failed unexpectedly (%s).", type(exc).__name__)
            current = self.get_job(job_id)
            failed_job = self._commit(
                current,
                status=ResearchStatus.FAILED,
                error="Research stopped because of an unexpected backend error.",
                progress=current.progress.model_copy(update={
                    "stage": "failed", "message": "Research stopped unexpectedly.",
                }),
            )
            return failed_job

        current = self.get_job(job_id)
        if current.status in {ResearchStatus.CANCELLED, ResearchStatus.PAUSED}:
            return current
        finished_job = self._commit(
            current,
            status=result.status,
            task_name=result.task_name,
            result=result,
            error=result.error,
            progress=current.progress.model_copy(update={
                "stage": "completed" if result.status is ResearchStatus.COMPLETED else result.status.value,
                "message": "Research completed." if result.status is ResearchStatus.COMPLETED else (result.error or "Research finished with limitations."),
            }),
        )
        try:
            self._graph.ingest_research(
                result,
                project_id=running_job.request.project_id,
                job_id=job_id,
            )
        except Exception as exc:
            _LOG.warning("Evidence graph ingestion was skipped (%s).", type(exc).__name__)
        return finished_job

    def pause_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        if job.status not in {ResearchStatus.QUEUED, ResearchStatus.RUNNING}:
            return job
        return self._commit(job, status=ResearchStatus.PAUSED, progress=job.progress.model_copy(update={
            "stage": "paused", "message": "Research is paused.",
        }))

    def resume_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        if job.status is not ResearchStatus.PAUSED:
            return job
        return self._commit(job, status=ResearchStatus.QUEUED, progress=job.progress.model_copy(update={
            "stage": "queued", "message": "Research is ready to resume.",
        }))

    def cancel_job(self, job_id: UUID) -> ResearchJob:
        job = self.get_job(job_id)
        if job.status in {ResearchStatus.COMPLETED, ResearchStatus.PARTIAL, ResearchStatus.FAILED, ResearchStatus.CANCELLED}:
            return job
        return self._commit(job, status=ResearchStatus.CANCELLED, error="Research was cancelled.", progress=job.progress.model_copy(update={
            "stage": "cancelled", "message": "Research was cancelled.",
        }))

    def continue_job(self, job_id: UUID) -> ResearchJob:
        source = self.get_job(job_id)
        if source.status not in {ResearchStatus.COMPLETED, ResearchStatus.PARTIAL, ResearchStatus.FAILED, ResearchStatus.CANCELLED}:
            raise ValueError("Only a terminal research job can be continued.")
        return self.create_job(source.request, parent_job_id=source.job_id)

    def submit_job(self, request: ResearchRequest) -> ResearchJob:
        job = self.create_job(request)
        return self.run_job(job.job_id)


class ResearchJobWorker:
    """Single local coordinator that drains durable queued jobs after startup."""

    def __init__(self, service: ResearchJobService, *, poll_seconds: float = 0.25) -> None:
        self._service = service
        self._poll_seconds = max(0.05, poll_seconds)
        self._stop = Event()
        self._thread: Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = Thread(target=self._run, name="fieldnote-research-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not current_thread():
            thread.join(timeout=2)
        self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                queued = self._service.list_queued_jobs(limit=16)
                for job in queued:
                    if self._stop.is_set():
                        return
                    self._service.run_job(job.job_id)
            except Exception as error:
                _LOG.error("Research worker iteration failed (%s).", type(error).__name__)
            self._stop.wait(self._poll_seconds)
