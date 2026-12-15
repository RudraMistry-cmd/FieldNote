"""SQLite-backed research job repository with transactional revisions."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from uuid import UUID

from app.models.research import (
    ResearchJob,
    ResearchDiagnostic,
    ResearchProgress,
    ResearchResult,
    ResearchStatus,
    ResearchTraceEvent,
)
from app.storage.config import DEFAULT_DATABASE_PATH, LEGACY_JOBS_PATH, database_path

_LOG = logging.getLogger(__name__)
_SQLITE_HEADER = b"SQLite format 3\x00"


class ResearchJobConflictError(RuntimeError):
    """Raised when a job update loses a revision race."""


class SqliteResearchJobStore:
    """Persist jobs, progress and bounded events in a local SQLite database."""

    def __init__(self, path: Path | None = None, *, migrate_legacy: bool = True,
                 recover: bool = True) -> None:
        self.path = Path(path or database_path())
        self._lock = RLock()
        self._prepare_path()
        self._initialize()
        if migrate_legacy:
            self._migrate_legacy_json()
        if recover:
            self.recover_interrupted_jobs()

    def limit_inflight(self, limit: int) -> None:
        if not 1 <= limit <= 16:
            raise ValueError("Invalid queue capacity.")
        with self._connection() as connection:
            connection.executescript(f"""
                BEGIN IMMEDIATE;
                DROP TRIGGER IF EXISTS limit_inflight;
                CREATE TRIGGER limit_inflight BEFORE INSERT ON research_jobs
                WHEN NEW.status IN ('queued','running','paused')
                  AND NOT EXISTS (SELECT 1 FROM research_jobs WHERE job_id=NEW.job_id)
                  AND (SELECT count(*) FROM research_jobs WHERE status IN ('queued','running','paused')) >= {limit}
                BEGIN
                    SELECT RAISE(ABORT, 'workspace_queue_full');
                END;
                COMMIT;
            """)

    def _prepare_path(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists() or self.path.stat().st_size == 0:
            return
        try:
            with self.path.open("rb") as stream:
                header = stream.read(len(_SQLITE_HEADER))
        except OSError:
            return
        if header == _SQLITE_HEADER:
            return
        backup = self.path.with_name(f"{self.path.name}.corrupt")
        try:
            shutil.move(str(self.path), str(backup))
            _LOG.warning("Existing research database was not valid SQLite; it was quarantined.")
        except OSError:
            _LOG.warning("Existing research database could not be opened; continuing with a new database.")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS research_jobs (
                    job_id TEXT PRIMARY KEY,
                    parent_job_id TEXT,
                    question_json TEXT NOT NULL,
                    task_name TEXT,
                    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
                    status TEXT NOT NULL,
                    result_json TEXT,
                    error TEXT,
                    progress_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS research_job_events (
                    job_id TEXT NOT NULL REFERENCES research_jobs(job_id) ON DELETE CASCADE,
                    sequence INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    message TEXT NOT NULL,
                    query TEXT,
                    url TEXT,
                    PRIMARY KEY (job_id, sequence)
                );
                CREATE TABLE IF NOT EXISTS research_job_checkpoints (
                    job_id TEXT PRIMARY KEY REFERENCES research_jobs(job_id) ON DELETE CASCADE,
                    stage TEXT NOT NULL,
                    message TEXT NOT NULL,
                    completed_steps INTEGER NOT NULL,
                    total_steps INTEGER,
                    updated_at TEXT NOT NULL,
                    revision INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_research_jobs_created
                    ON research_jobs (created_at DESC, job_id DESC);
                CREATE INDEX IF NOT EXISTS idx_research_jobs_status
                    ON research_jobs (status, updated_at DESC);
                INSERT OR IGNORE INTO schema_migrations(version, applied_at)
                    VALUES (1, CURRENT_TIMESTAMP);
                INSERT OR IGNORE INTO schema_migrations(version, applied_at)
                    VALUES (2, CURRENT_TIMESTAMP);
                """
            )

    def _migrate_legacy_json(self) -> None:
        # A custom database may belong to a different workspace or test.
        # Never import the local user's legacy history into that database.
        if self.path.resolve() != DEFAULT_DATABASE_PATH.resolve() or self._has_jobs():
            return
        try:
            payload = json.loads(LEGACY_JOBS_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, OSError, json.JSONDecodeError):
            return
        records = payload if isinstance(payload, list) else []
        migrated = 0
        for record in records:
            try:
                job = ResearchJob.model_validate(record)
                self.add(job)
                migrated += 1
            except Exception:
                continue
        if migrated:
            _LOG.info("Migrated %s legacy research job(s) into SQLite.", migrated)

    def _has_jobs(self) -> bool:
        with self._connection() as connection:
            return connection.execute("SELECT 1 FROM research_jobs LIMIT 1").fetchone() is not None

    @staticmethod
    def _json(value: object) -> str:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _row_payload(row: sqlite3.Row) -> dict[str, object]:
        result = json.loads(row["result_json"]) if row["result_json"] else None
        progress = json.loads(row["progress_json"])
        return {
            "job_id": row["job_id"],
            "parent_job_id": row["parent_job_id"],
            "request": json.loads(row["question_json"]),
            "task_name": row["task_name"],
            "archived": bool(row["archived"]),
            "status": row["status"],
            "result": result,
            "error": row["error"],
            "progress": progress,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "revision": row["revision"],
        }

    @classmethod
    def _decode(cls, row: sqlite3.Row) -> ResearchJob | None:
        try:
            return ResearchJob.model_validate(cls._row_payload(row))
        except (TypeError, ValueError, json.JSONDecodeError):
            _LOG.warning("Ignoring malformed persisted research job record.")
            return None

    def _write_job(self, connection: sqlite3.Connection, job: ResearchJob) -> None:
        connection.execute(
            """
            INSERT INTO research_jobs(
                job_id, parent_job_id, question_json, task_name, archived, status,
                result_json, error, progress_json, created_at, updated_at, revision
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                parent_job_id=excluded.parent_job_id,
                question_json=excluded.question_json,
                task_name=excluded.task_name,
                archived=excluded.archived,
                status=excluded.status,
                result_json=excluded.result_json,
                error=excluded.error,
                progress_json=excluded.progress_json,
                created_at=excluded.created_at,
                updated_at=excluded.updated_at,
                revision=excluded.revision
            """,
            (
                str(job.job_id),
                str(job.parent_job_id) if job.parent_job_id else None,
                self._json(job.request.model_dump(mode="json")),
                job.task_name,
                int(job.archived),
                job.status.value,
                self._json(job.result.model_dump(mode="json")) if job.result else None,
                job.error,
                self._json(job.progress.model_dump(mode="json")),
                job.created_at.isoformat(),
                job.updated_at.isoformat(),
                job.revision,
            ),
        )
        connection.execute("DELETE FROM research_job_events WHERE job_id = ?", (str(job.job_id),))
        for sequence, event in enumerate(job.progress.events):
            connection.execute(
                """
                INSERT INTO research_job_events(job_id, sequence, timestamp, stage, message, query, url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (str(job.job_id), sequence, event.timestamp.isoformat(), event.stage, event.message, event.query, event.url),
            )
        connection.execute(
            """
            INSERT INTO research_job_checkpoints(job_id, stage, message, completed_steps, total_steps, updated_at, revision)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                stage=excluded.stage,
                message=excluded.message,
                completed_steps=excluded.completed_steps,
                total_steps=excluded.total_steps,
                updated_at=excluded.updated_at,
                revision=excluded.revision
            """,
            (
                str(job.job_id), job.progress.stage, job.progress.message,
                job.progress.completed_steps, job.progress.total_steps,
                job.updated_at.isoformat(), job.revision,
            ),
        )

    def add(self, job: ResearchJob) -> None:
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if job.request.workflow and not connection.execute(
                """SELECT 1 FROM workflow_runs w WHERE w.id=? AND w.status='running' AND w.project_id IS ?
                   AND (w.project_id IS NULL OR EXISTS (SELECT 1 FROM projects p WHERE p.id=w.project_id AND p.deleted=0))""",
                (str(job.request.workflow.workflow_id), str(job.request.project_id) if job.request.project_id else None),
            ).fetchone():
                raise KeyError("Workflow no longer accepts research jobs.")
            if connection.execute("SELECT 1 FROM research_jobs WHERE job_id = ?", (str(job.job_id),)).fetchone():
                connection.rollback()
                raise ValueError(f"Research job '{job.job_id}' already exists")
            self._write_job(connection, job)
            connection.commit()

    def get(self, job_id: UUID) -> ResearchJob | None:
        with self._lock, self._connection() as connection:
            row = connection.execute("SELECT * FROM research_jobs WHERE job_id = ?", (str(job_id),)).fetchone()
            return self._decode(row) if row else None

    def replace(self, job: ResearchJob) -> None:
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute("SELECT revision FROM research_jobs WHERE job_id = ?", (str(job.job_id),)).fetchone()
            if current is None:
                connection.rollback()
                raise LookupError(job.job_id)
            if job.revision < current["revision"]:
                connection.rollback()
                raise ResearchJobConflictError(f"Research job '{job.job_id}' has an obsolete revision.")
            self._write_job(connection, job)
            connection.commit()

    def compare_and_set(self, job: ResearchJob, expected_revision: int) -> None:
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute("SELECT revision FROM research_jobs WHERE job_id = ?", (str(job.job_id),)).fetchone()
            if current is None:
                connection.rollback()
                raise LookupError(job.job_id)
            if current["revision"] != expected_revision:
                connection.rollback()
                raise ResearchJobConflictError(f"Research job '{job.job_id}' changed while it was being updated.")
            self._write_job(connection, job)
            connection.commit()

    def remove(self, job_id: UUID) -> None:
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            result = connection.execute("DELETE FROM research_jobs WHERE job_id = ?", (str(job_id),))
            if result.rowcount == 0:
                connection.rollback()
                raise LookupError(job_id)
            connection.commit()

    def list(self, limit: int = 50, include_archived: bool = False) -> list[ResearchJob]:
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM research_jobs WHERE (? OR archived = 0) ORDER BY created_at DESC, job_id DESC LIMIT ?",
                (int(include_archived), limit),
            ).fetchall()
            return [job for row in rows if (job := self._decode(row)) is not None]

    def list_queued(self, limit: int = 50) -> list[ResearchJob]:
        """Return queued work oldest-first so an old job cannot be starved."""
        with self._lock, self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM research_jobs WHERE status = 'queued' ORDER BY created_at ASC, job_id ASC LIMIT ?",
                (limit,),
            ).fetchall()
            return [job for row in rows if (job := self._decode(row)) is not None]

    def recover_interrupted_jobs(self) -> int:
        message = "Research was interrupted when the backend stopped before completion."
        recovered = 0
        with self._lock, self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                "SELECT * FROM research_jobs WHERE status = 'running' ORDER BY created_at, job_id"
            ).fetchall()
            for row in rows:
                job = self._decode(row)
                if job is None:
                    continue
                status = ResearchStatus.PARTIAL if job.result else ResearchStatus.FAILED
                result = job.result
                if result is not None:
                    result = result.model_copy(update={"status": ResearchStatus.PARTIAL, "error": message})
                event = ResearchTraceEvent(stage="recovery", message=message)
                progress = job.progress.model_copy(update={
                    "stage": "recovered",
                    "message": message,
                    "events": [*job.progress.events, event][-64:],
                    "diagnostic": ResearchDiagnostic(code="interrupted", stage=job.progress.stage),
                })
                updated = job.model_copy(update={
                    "status": status,
                    "result": result,
                    "error": message,
                    "progress": progress,
                    "updated_at": datetime.now(UTC),
                    "revision": job.revision + 1,
                })
                self._write_job(connection, updated)
                recovered += 1
            connection.commit()
        return recovered
