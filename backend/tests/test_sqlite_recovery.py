from pathlib import Path
import json
import sqlite3
from threading import Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import pytest

import app.storage.research_jobs as research_storage
from app.models.research import ResearchJob, ResearchProgress, ResearchRequest, ResearchResult, ResearchStatus
from app.services.research_jobs import (
    InMemoryResearchJobStore,
    PersistentResearchJobStore,
    ResearchJobConflictError,
    ResearchJobService,
    ResearchJobWorker,
)


def request(question: str = "What survives a restart?") -> ResearchRequest:
    return ResearchRequest(question=question)


def test_legacy_history_only_migrates_to_default_database(tmp_path: Path, monkeypatch) -> None:
    legacy = tmp_path / "legacy.json"
    default = tmp_path / "default.sqlite3"
    custom = tmp_path / "isolated.sqlite3"
    job = ResearchJob(job_id=uuid4(), request=request(), status=ResearchStatus.COMPLETED)
    legacy.write_text(json.dumps([job.model_dump(mode="json")]), encoding="utf-8")
    monkeypatch.setattr(research_storage, "LEGACY_JOBS_PATH", legacy)
    monkeypatch.setattr(research_storage, "DEFAULT_DATABASE_PATH", default)
    monkeypatch.setenv("WRA_RESEARCH_DATABASE_PATH", str(custom))

    isolated = research_storage.SqliteResearchJobStore()
    assert isolated.get(job.job_id) is None
    migrated = research_storage.SqliteResearchJobStore(default)
    assert migrated.get(job.job_id) == job


def test_sqlite_schema_and_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    store = PersistentResearchJobStore(path)
    job = ResearchJob(
        job_id=uuid4(), request=request(), status=ResearchStatus.COMPLETED,
        result=ResearchResult(status=ResearchStatus.COMPLETED, answer="done"),
        progress=ResearchProgress(stage="completed", message="Complete."),
    )
    store.add(job)

    connection = store._connect()  # type: ignore[attr-defined]
    try:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"schema_migrations", "research_jobs", "research_job_events", "research_job_checkpoints"} <= tables
    finally:
        connection.close()

    reopened = PersistentResearchJobStore(path)
    assert reopened.get(job.job_id) == job
    assert (path.parent / "jobs.sqlite3-wal").exists() or path.exists()
    assert reopened.list() == [job]


def test_persistence_survives_service_reinstantiation(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    class Runner:
        def run(self, _request):
            return ResearchResult(status=ResearchStatus.COMPLETED, answer="done")

    first = ResearchJobService(store=PersistentResearchJobStore(path), runner=Runner())
    created = first.submit_job(request())
    renamed = first.rename_job(created.job_id, "Durable restart check")

    second = ResearchJobService(store=PersistentResearchJobStore(path))
    assert second.get_job(created.job_id) == renamed


def test_recovery_marks_interrupted_work_and_is_idempotent(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    store = PersistentResearchJobStore(path)
    job = ResearchJob(
        job_id=uuid4(), request=request(), status=ResearchStatus.RUNNING,
        progress=ResearchProgress(stage="retrieving", message="Retrieving source."),
    )
    store.add(job)

    recovered = PersistentResearchJobStore(path)
    restored = recovered.get(job.job_id)
    assert recovered.recover_interrupted_jobs() == 0
    assert restored is not None
    assert restored.status is ResearchStatus.FAILED
    assert restored.error and "interrupted" in restored.error
    assert restored.progress.stage == "recovered"
    assert restored.revision == 1


def test_queued_job_survives_store_reinstantiation(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    first = PersistentResearchJobStore(path)
    job = ResearchJob(job_id=uuid4(), request=request(), status=ResearchStatus.QUEUED)
    first.add(job)

    reopened = PersistentResearchJobStore(path)
    restored = reopened.get(job.job_id)
    assert restored is not None
    assert restored.status is ResearchStatus.QUEUED
    assert restored.revision == job.revision
    assert reopened.recover_interrupted_jobs() == 0


def test_worker_executes_queued_job_after_sqlite_reinstantiation(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    first = ResearchJobService(store=PersistentResearchJobStore(path))
    created = first.create_job(request("Execute after restart"))
    completed = Event()

    class Runner:
        def run(self, _request):
            completed.set()
            return ResearchResult(status=ResearchStatus.COMPLETED, answer="done")

    restarted = ResearchJobService(store=PersistentResearchJobStore(path), runner=Runner())
    worker = ResearchJobWorker(restarted, poll_seconds=0.01)
    worker.start()
    try:
        assert completed.wait(timeout=2)
        deadline = monotonic() + 2
        while restarted.get_job(created.job_id).status is ResearchStatus.RUNNING and monotonic() < deadline:
            sleep(0.01)
        assert restarted.get_job(created.job_id).status is ResearchStatus.COMPLETED
    finally:
        worker.stop()


def test_queued_work_is_claimed_oldest_first(tmp_path: Path) -> None:
    store = PersistentResearchJobStore(tmp_path / "jobs.sqlite3")
    jobs = [ResearchJob(job_id=uuid4(), request=request(str(index))) for index in range(20)]
    for job in jobs:
        store.add(job)
    assert [job.job_id for job in store.list_queued(limit=3)] == [job.job_id for job in jobs[:3]]


def test_recovery_preserves_partial_result(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    store = PersistentResearchJobStore(path)
    partial = ResearchResult(status=ResearchStatus.PARTIAL, answer="Partial answer", error="Some sources failed")
    job = ResearchJob(job_id=uuid4(), request=request(), status=ResearchStatus.RUNNING, result=partial)
    store.add(job)

    restored = PersistentResearchJobStore(path).get(job.job_id)
    assert restored is not None
    assert restored.status is ResearchStatus.PARTIAL
    assert restored.result and restored.result.answer == "Partial answer"


def test_pause_resume_cancel_and_continuation() -> None:
    store = InMemoryResearchJobStore()
    service = ResearchJobService(store=store)
    created = service.create_job(request())
    paused = service.pause_job(created.job_id)
    assert paused.status is ResearchStatus.PAUSED
    resumed = service.resume_job(created.job_id)
    assert resumed.status is ResearchStatus.QUEUED
    cancelled = service.cancel_job(created.job_id)
    assert cancelled.status is ResearchStatus.CANCELLED
    continuation = service.continue_job(created.job_id)
    assert continuation.parent_job_id == created.job_id
    assert continuation.status is ResearchStatus.QUEUED

    class Runner:
        def run(self, _request):
            return ResearchResult(status=ResearchStatus.COMPLETED, answer="done")

    completed = ResearchJobService(store=store, runner=Runner()).submit_job(request("Terminal source"))
    second_continuation = service.continue_job(completed.job_id)
    assert second_continuation.parent_job_id == completed.job_id
    assert second_continuation.job_id != completed.job_id
    assert second_continuation.status is ResearchStatus.QUEUED


def test_stale_revision_is_rejected(tmp_path: Path) -> None:
    store = PersistentResearchJobStore(tmp_path / "jobs.sqlite3")
    job = ResearchJob(job_id=uuid4(), request=request())
    store.add(job)
    current = ResearchJobService(store=store).rename_job(job.job_id, "Current name")
    stale = current.model_copy(update={"revision": 0, "task_name": "Stale name"})
    with pytest.raises(ResearchJobConflictError):
        store.compare_and_set(stale, expected_revision=0)


def test_duplicate_workers_do_not_both_claim_job(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    started = Event()
    release = Event()

    class SlowRunner:
        def run(self, _request):
            started.set()
            release.wait(timeout=5)
            return ResearchResult(status=ResearchStatus.COMPLETED, answer="done")

    first = ResearchJobService(store=PersistentResearchJobStore(path), runner=SlowRunner())
    second = ResearchJobService(store=PersistentResearchJobStore(path), runner=SlowRunner())
    job = first.create_job(request())
    results = []
    worker = Thread(target=lambda: results.append(first.run_job(job.job_id)))
    worker.start()
    assert started.wait(timeout=5)
    second_result = second.run_job(job.job_id)
    release.set()
    worker.join(timeout=5)
    assert second_result.status is ResearchStatus.RUNNING
    assert results and results[0].status is ResearchStatus.COMPLETED


def test_malformed_database_is_quarantined(tmp_path: Path) -> None:
    path = tmp_path / "jobs.sqlite3"
    path.write_text("not sqlite", encoding="utf-8")
    store = PersistentResearchJobStore(path)
    assert store.list() == []
    assert path.with_name("jobs.sqlite3.corrupt").exists()


def test_archive_list_limit_and_delete(tmp_path: Path) -> None:
    service = ResearchJobService(store=PersistentResearchJobStore(tmp_path / "jobs.sqlite3"))
    first = service.create_job(request("First"))
    second = service.create_job(request("Second"))
    archived = service.archive_job(first.job_id)
    assert service.list_jobs(limit=1) == [second]
    assert service.list_jobs(include_archived=True)[0].job_id == second.job_id
    assert archived.archived is True
    service.delete_job(first.job_id)
    assert service.list_jobs(include_archived=True) == [second]
