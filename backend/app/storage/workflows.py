from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID

from app.models.workflows import TaskStatus, WorkflowOutput, WorkflowRun, WorkflowStatus
from app.storage.config import database_path


class WorkflowStore:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or database_path()); self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS workflow_runs(id TEXT PRIMARY KEY, project_id TEXT, payload TEXT NOT NULL, status TEXT NOT NULL, revision INTEGER NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_tasks(id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_attempts(id TEXT PRIMARY KEY, task_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workflow_outputs(id TEXT PRIMARY KEY, workflow_id TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_workflow_project ON workflow_runs(project_id, created_at DESC);
            """)

    def _connect(self):
        c = sqlite3.connect(self.path, timeout=15, isolation_level=None); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON"); return c
    @contextmanager
    def _connection(self):
        c = self._connect()
        try: yield c
        finally: c.close()

    def save_run(self, run: WorkflowRun):
        with self._connection() as c: c.execute("INSERT OR REPLACE INTO workflow_runs VALUES(?,?,?,?,?,?)", (str(run.id), str(run.project_id) if run.project_id else None, run.model_dump_json(), run.status.value, run.revision, run.created_at.isoformat()))
        return run
    def get_run(self, workflow_id: UUID):
        with self._connection() as c: row = c.execute("SELECT payload FROM workflow_runs WHERE id=?", (str(workflow_id),)).fetchone()
        return WorkflowRun.model_validate_json(row['payload']) if row else None
    def list_runs(self, project_id: UUID | None = None):
        with self._connection() as c: rows = c.execute("SELECT payload FROM workflow_runs WHERE project_id IS ? ORDER BY created_at DESC", (str(project_id) if project_id else None,)).fetchall()
        return [WorkflowRun.model_validate_json(r['payload']) for r in rows]
    def save_task(self, task):
        with self._connection() as c: c.execute("INSERT OR REPLACE INTO workflow_tasks VALUES(?,?,?,?)", (str(task.id), str(task.workflow_id), task.model_dump_json(), task.status.value))
        return task
    def tasks(self, workflow_id: UUID):
        with self._connection() as c: rows = c.execute("SELECT payload FROM workflow_tasks WHERE workflow_id=?", (str(workflow_id),)).fetchall()
        from app.models.workflows import WorkflowTask
        return [WorkflowTask.model_validate_json(r['payload']) for r in rows]
    def save_tasks(self, tasks):
        for task in tasks: self.save_task(task)
    def save_output(self, output: WorkflowOutput):
        with self._connection() as c: c.execute("INSERT OR REPLACE INTO workflow_outputs VALUES(?,?,?,?)", (str(output.id), str(output.workflow_id), output.model_dump_json(), output.created_at.isoformat()))
        return output
    def output(self, workflow_id: UUID):
        with self._connection() as c: row = c.execute("SELECT payload FROM workflow_outputs WHERE workflow_id=? ORDER BY created_at DESC LIMIT 1", (str(workflow_id),)).fetchone()
        return WorkflowOutput.model_validate_json(row['payload']) if row else None
    def delete_project(self, project_id: UUID):
        with self._connection() as c:
            ids = [r['id'] for r in c.execute("SELECT id FROM workflow_runs WHERE project_id=?", (str(project_id),)).fetchall()]
            for item in ids:
                c.execute("DELETE FROM workflow_tasks WHERE workflow_id=?", (item,)); c.execute("DELETE FROM workflow_outputs WHERE workflow_id=?", (item,)); c.execute("DELETE FROM workflow_runs WHERE id=?", (item,))
